# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""OpenRouter through its OpenAI-compatible chat completions API.

The agent keeps its history in Gemini's JSON shape. This module converts that history to the
OpenAI message shape on the way out, and turns the streamed answer back into the same normalised
chunks Gemini yields, so the agent does not know which provider answered.

The model is the one set in Lumen Chat Settings (default ``@preset/lumen``), not the Gemini model
name the agent asks for. Web search and thinking levels are not sent.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator

import frappe
import requests
from frappe import _

from lumen_assistant.chat.engine import constants
from lumen_assistant.chat.engine.providers.base import BaseLLMProvider, ProviderError, SafetyBlocked
from lumen_assistant.chat.engine.tokens import policy

URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "@preset/lumen"
_RETRYABLE = {429, 500, 502, 503, 504}
_NEEDS_CACHE_CONTROL = ("anthropic/", "claude", "@preset/")
_EFFORTS = {"minimal": "low", "low": "low", "medium": "medium", "high": "high"}


def settings() -> tuple[str, str]:
    """(api key, model) from Lumen Chat Settings. Raises when no key is saved."""
    doc = frappe.get_single("Lumen Chat Settings")
    key = doc.get_password("openrouter_api_key", raise_exception=False)
    if not key:
        raise ProviderError(_("No OpenRouter API key is set. Add one in Lumen Chat Settings."), status=401)
    return key, (doc.openrouter_model or "").strip() or DEFAULT_MODEL


def _text_of(parts: Iterable[dict]) -> str:
    return "".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought"))


def to_openai_messages(system: str, contents: list[dict]) -> list[dict]:
    """Gemini-shaped turns to OpenAI messages. Tool results become ``tool`` messages."""
    messages = [{"role": "system", "content": system}] if system else []
    for turn in contents:
        parts = turn.get("parts") or []
        if turn.get("role") == "model":
            calls = [p["function_call"] for p in parts if p.get("function_call")]
            text = _text_of(parts)
            if not text and not calls:
                continue
            message = {"role": "assistant", "content": text or None}
            if turn.get("reasoning_details"):
                # Returned unchanged: reasoning models need it to continue after a tool call.
                message["reasoning_details"] = turn["reasoning_details"]
            if calls:
                message["tool_calls"] = [
                    {
                        "id": call.get("id") or call["name"],
                        "type": "function",
                        "function": {"name": call["name"], "arguments": json.dumps(call.get("args") or {})},
                    }
                    for call in calls
                ]
            messages.append(message)
            continue

        for part in parts:
            result = part.get("function_response")
            if result:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": result.get("id") or result["name"],
                        "content": json.dumps(result.get("response") or {}, default=str),
                    }
                )
        content = []
        for part in parts:
            if part.get("text") and not part.get("thought"):
                content.append({"type": "text", "text": part["text"]})
            elif part.get("inline_data"):
                blob = part["inline_data"]
                url = f"data:{blob['mime_type']};base64,{blob['data']}"
                content.append({"type": "image_url", "image_url": {"url": url}})
        if content:
            messages.append({"role": "user", "content": content})
    return messages


def to_openai_tools(tools: list[dict]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool.get("parameters") or {"type": "object", "properties": {}},
            },
        }
        for tool in tools or []
    ]


def _join_details(details: list, pieces: list) -> None:
    """Streamed ``reasoning_details`` pieces with the same index and type are one block."""
    for piece in pieces:
        last = details[-1] if details else None
        if last and last.get("index") == piece.get("index") and last.get("type") == piece.get("type"):
            for key, value in piece.items():
                if key in ("text", "summary", "data") and isinstance(value, str):
                    last[key] = (last.get(key) or "") + value
                elif value is not None:
                    last[key] = value
        else:
            details.append(dict(piece))


def usage_from(usage: dict | None) -> dict:
    if not usage:
        return {}
    prompt_details = usage.get("prompt_tokens_details") or {}
    completion_details = usage.get("completion_tokens_details") or {}
    thinking = (
        completion_details.get("reasoning_tokens")
        or prompt_details.get("reasoning_tokens")
        or usage.get("reasoning_tokens")
        or 0
    )
    tool_prompt = prompt_details.get("tool_tokens") or prompt_details.get("tool_use_tokens") or 0
    cached = prompt_details.get("cached_tokens") or 0
    return {
        "prompt": usage.get("prompt_tokens") or 0,
        "cached": cached,
        "completion": usage.get("completion_tokens") or 0,
        "thinking": thinking,
        "tool_prompt": tool_prompt,
        "total": usage.get("total_tokens") or 0,
    }


def parse_stream(lines: Iterable[str]) -> Iterator[dict]:
    """SSE lines to normalised chunks. Tool-call pieces are joined and yielded after the text."""
    text_parts: list[str] = []
    calls: dict[int, dict] = {}
    finish_reason = None
    usage = None
    served = None
    reasoning_details: list[dict] = []
    for raw in lines:
        if not raw or not raw.startswith("data:"):
            continue
        payload = raw[len("data:") :].strip()
        if payload == "[DONE]":
            break
        chunk = json.loads(payload)
        if chunk.get("error"):
            raise ProviderError(str(chunk["error"].get("message") or chunk["error"]))
        served = chunk.get("model") or served  # the preset member that actually answered
        if chunk.get("usage"):
            usage = chunk["usage"]
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            reasoning = delta.get("reasoning") or delta.get("reasoning_content")
            if reasoning:
                yield {"type": "thinking", "text": reasoning}
            _join_details(reasoning_details, delta.get("reasoning_details") or [])
            if delta.get("content"):
                text_parts.append(delta["content"])
                yield {"type": "text", "text": delta["content"]}
            for piece in delta.get("tool_calls") or []:
                slot = calls.setdefault(piece.get("index", 0), {"id": None, "name": "", "arguments": ""})
                slot["id"] = piece.get("id") or slot["id"]
                fn = piece.get("function") or {}
                slot["name"] += fn.get("name") or ""
                slot["arguments"] += fn.get("arguments") or ""
            if choice.get("finish_reason"):
                finish_reason = choice["finish_reason"]

    if finish_reason == "content_filter":
        raise SafetyBlocked(_("The answer was blocked by the model's safety filter (content_filter)."))

    parts: list[dict] = []
    if text_parts:
        parts.append({"text": "".join(text_parts)})
    cut = finish_reason == "length"  # a call cut at the output limit is never run
    for index in sorted(calls):
        call = calls[index]
        try:
            args = json.loads(call["arguments"] or "{}")
        except json.JSONDecodeError as exc:
            if not cut:
                error = ProviderError(_("The model returned invalid tool arguments."), retryable=True)
                error.invalid_arguments = True
                raise error from exc
            args = {}
        call_id = call["id"] or frappe.generate_hash(length=12)
        parts.append({"function_call": {"id": call_id, "name": call["name"], "args": args}})
        yield {"type": "tool_call", "id": call_id, "name": call["name"], "args": args}
    if usage:
        yield {"type": "usage", **usage_from(usage), "model": served, "cost_usd": usage.get("cost")}
    content = {"role": "model", "parts": parts}
    if reasoning_details:
        content["reasoning_details"] = reasoning_details
    yield {
        "type": "finish",
        "reason": "tool_calls" if calls and not cut else finish_reason,
        "content": content,
    }


class OpenRouterProvider(BaseLLMProvider):
    name = "openrouter"
    own_routing = True  # the request's ``models`` list is the fallback chain

    def __init__(self):
        self.api_key, self.model = settings()

    def _post(self, body: dict, *, stream: bool, timeout: float | None = None):
        headers = {"Authorization": f"Bearer {self.api_key}", "X-Title": "Lumen Assistant"}
        try:
            response = requests.post(
                URL,
                headers=headers,
                json=body,
                stream=stream,
                timeout=timeout or constants.PROVIDER_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            raise ProviderError(str(exc), retryable=True) from exc
        if response.status_code >= 400:
            try:
                message = response.json().get("error", {}).get("message") or response.text
            except ValueError:
                message = response.text
            retry_after = response.headers.get("retry-after", "")
            raise ProviderError(
                str(message)[:500],
                status=response.status_code,
                retryable=response.status_code in _RETRYABLE,
                retry_after=float(retry_after) if retry_after.replace(".", "", 1).isdigit() else None,
            )
        # SSE responses often omit charset=utf-8, which makes requests default to ISO-8859-1.
        response.encoding = "utf-8"
        return response

    def _model(self, model: str | None) -> str:
        """The tier's model from the router; the configured one for a catalogue (Gemini) id."""
        return model if model and model not in constants.MODELS else self.model

    def _body(self, model: str | None, messages: list[dict], max_output: int) -> dict:
        chosen = self._model(model)
        body = {"model": chosen, "messages": messages, "max_tokens": max_output}
        fallbacks = [m for m in policy.openrouter_fallbacks() if m != chosen]
        if fallbacks:
            body["models"] = fallbacks[:3]
        if messages and messages[0]["role"] == "system" and any(n in chosen for n in _NEEDS_CACHE_CONTROL):
            messages[0]["content"] = [
                {"type": "text", "text": messages[0]["content"], "cache_control": {"type": "ephemeral"}}
            ]
        return body

    def stream(
        self, *, model, system, contents, tools, thinking_level, web_search, max_output, timeout=None
    ) -> Iterator[dict]:
        body = self._body(model, to_openai_messages(system, contents), max_output)
        body["stream"] = True
        body["stream_options"] = {"include_usage": True}
        declared = to_openai_tools(tools)
        if web_search:
            declared.append({"type": "openrouter:web_search"})
        if declared:
            body["tools"] = declared
        if thinking_level in _EFFORTS:
            body["reasoning"] = {"effort": _EFFORTS[thinking_level]}
        response = self._post(body, stream=True, timeout=timeout)
        try:
            yield from parse_stream(response.iter_lines(decode_unicode=True))
        except requests.RequestException as exc:
            raise ProviderError(str(exc), retryable=True) from exc

    def generate(self, *, model, system, prompt, max_output=1024):
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}
        ]
        data = self._post(self._body(model, messages, max_output), stream=False).json()
        if data.get("error"):
            raise ProviderError(str(data["error"].get("message") or data["error"]))
        choice = (data.get("choices") or [{}])[0]
        text = ((choice.get("message") or {}).get("content") or "").strip()
        usage = usage_from(data.get("usage"))
        if usage:
            usage["cost_usd"] = (data.get("usage") or {}).get("cost")
            usage["model"] = data.get("model")
        return text, usage
