# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Google Gemini through the official ``google-genai`` SDK.

Model turns are kept as the SDK's own JSON (``Content.model_dump(mode="json")``) so thought
signatures go back to Gemini byte for byte on the next request; a missing signature is a 400.
"""

from __future__ import annotations

from collections.abc import Iterator

import frappe
from frappe import _

from lumen_assistant.chat.engine import constants
from lumen_assistant.chat.engine.providers.base import BaseLLMProvider, ProviderError, SafetyBlocked

_SAFETY_REASONS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY"}


def _api_key() -> str:
    key = frappe.get_single("Lumen Chat Settings").get_password("gemini_api_key", raise_exception=False)
    if not key:
        raise ProviderError(_("No Gemini API key is set. Add one in Lumen Chat Settings."), status=401)
    return key


def usage_from(meta) -> dict:
    """Gemini's usage_metadata as recorded; total is Gemini's own figure, never re-added."""
    if meta is None:
        return {}
    return {
        "prompt": meta.prompt_token_count or 0,
        "cached": meta.cached_content_token_count or 0,
        "completion": meta.candidates_token_count or 0,
        "thinking": meta.thoughts_token_count or 0,
        "tool_prompt": meta.tool_use_prompt_token_count or 0,
        "total": meta.total_token_count or 0,
    }


def _wrap_error(exc: Exception) -> ProviderError:
    from google.genai import errors

    if isinstance(exc, errors.APIError):
        status = getattr(exc, "code", None)
        retry_after = None
        response = getattr(exc, "response", None)
        headers = getattr(response, "headers", None) or {}
        if headers.get("retry-after"):
            try:
                retry_after = float(headers["retry-after"])
            except (TypeError, ValueError):
                retry_after = None
        retryable = status == 429 or (status is not None and status >= 500)
        return ProviderError(str(exc), status=status, retryable=retryable, retry_after=retry_after)
    # Transport failures (timeouts, resets) are retryable.
    return ProviderError(str(exc), retryable=True)


class GeminiProvider(BaseLLMProvider):
    def __init__(self):
        from google import genai
        from google.genai import types

        self.types = types
        self.client = genai.Client(
            api_key=_api_key(),
            http_options=types.HttpOptions(timeout=constants.PROVIDER_TIMEOUT_SECONDS * 1000),
        )

    def _config(self, *, system, tools, thinking_level, web_search, max_output, timeout=None):
        t = self.types
        tool_list = []
        if tools:
            tool_list.append(
                t.Tool(
                    function_declarations=[
                        t.FunctionDeclaration(
                            name=tool["name"],
                            description=tool.get("description") or "",
                            parameters_json_schema=tool.get("parameters")
                            or {"type": "object", "properties": {}},
                        )
                        for tool in tools
                    ]
                )
            )
        if web_search:
            tool_list.append(t.Tool(google_search=t.GoogleSearch()))
        thinking = None
        if thinking_level:
            thinking = t.ThinkingConfig(thinking_level=thinking_level.upper(), include_thoughts=True)
        tool_config = None
        if web_search and tools and hasattr(t, "ToolConfig"):
            tool_config = t.ToolConfig(include_server_side_tool_invocations=True)
        return t.GenerateContentConfig(
            system_instruction=system or None,
            tools=tool_list or None,
            tool_config=tool_config,
            thinking_config=thinking,
            max_output_tokens=max_output,
            http_options=t.HttpOptions(timeout=int((timeout or constants.PROVIDER_TIMEOUT_SECONDS) * 1000)),
            # The engine runs tools itself, through the registry and its permission checks.
            automatic_function_calling=t.AutomaticFunctionCallingConfig(disable=True),
        )

    def _contents(self, contents: list[dict]):
        # Another provider's opaque fields are not part of Gemini's Content.
        return [
            self.types.Content.model_validate({"role": c.get("role"), "parts": c.get("parts")})
            for c in contents
        ]

    def stream(
        self, *, model, system, contents, tools, thinking_level, web_search, max_output, timeout=None
    ) -> Iterator[dict]:
        config = self._config(
            system=system,
            tools=tools,
            thinking_level=thinking_level,
            web_search=web_search,
            max_output=max_output,
            timeout=timeout,
        )
        try:
            yield from self._stream_once(model, self._contents(contents), config)
        except ProviderError:
            raise
        except Exception as exc:
            raise _wrap_error(exc) from exc

    def _stream_once(self, model, request, config) -> Iterator[dict]:
        model_parts: list = []
        usage = {}
        finish_reason = None
        for response in self.client.models.generate_content_stream(
            model=model, contents=request, config=config
        ):
            if response.prompt_feedback and response.prompt_feedback.block_reason:
                raise SafetyBlocked(
                    _("The request was blocked by the model's safety filter ({0}).").format(
                        response.prompt_feedback.block_reason
                    )
                )
            if response.usage_metadata:
                usage = usage_from(response.usage_metadata)
            for candidate in response.candidates or []:
                if candidate.finish_reason:
                    finish_reason = str(getattr(candidate.finish_reason, "value", candidate.finish_reason))
                grounding = candidate.grounding_metadata
                if grounding and grounding.grounding_chunks:
                    sources = [
                        {"title": c.web.title or c.web.domain or c.web.uri, "url": c.web.uri}
                        for c in grounding.grounding_chunks
                        if c.web and c.web.uri
                    ]
                    if sources:
                        yield {"type": "grounding", "sources": sources}
                for part in (candidate.content.parts if candidate.content else None) or []:
                    model_parts.append(part)
                    produced = True
                    if part.function_call:
                        fc = part.function_call
                        yield {
                            "type": "tool_call",
                            "id": fc.id or frappe.generate_hash(length=12),
                            "name": fc.name,
                            "args": dict(fc.args or {}),
                        }
                    elif part.text and part.thought:
                        yield {"type": "thinking", "text": part.text}
                    elif part.text:
                        yield {"type": "text", "text": part.text}
        if finish_reason in _SAFETY_REASONS:
            raise SafetyBlocked(
                _("The answer was blocked by the model's safety filter ({0}).").format(finish_reason)
            )
        if usage:
            yield {"type": "usage", **usage}
        content = self.types.Content(role="model", parts=_merge_text_parts(model_parts))
        yield {
            "type": "finish",
            "reason": finish_reason,
            "content": content.model_dump(mode="json", exclude_none=True),
        }

    def generate(self, *, model, system, prompt, max_output=1024):
        t = self.types
        config = t.GenerateContentConfig(system_instruction=system or None, max_output_tokens=max_output)
        try:
            response = self.client.models.generate_content(model=model, contents=prompt, config=config)
        except Exception as exc:
            raise _wrap_error(exc) from exc
        return (response.text or "").strip(), usage_from(response.usage_metadata)


def _merge_text_parts(parts: list) -> list:
    """Join consecutive streamed text pieces into one part; signatures stay on their own part."""
    merged = []
    for part in parts:
        prev = merged[-1] if merged else None
        mergeable = (
            prev is not None
            and part.text
            and prev.text
            and not part.function_call
            and not prev.function_call
            and bool(part.thought) == bool(prev.thought)
            and not part.thought_signature
            and not prev.thought_signature
        )
        if mergeable:
            merged[-1] = prev.model_copy(update={"text": prev.text + part.text})
        else:
            merged.append(part)
    return merged
