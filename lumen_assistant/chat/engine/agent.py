# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""One chat turn: model calls, tool calls, approvals, cancel, and token accounting.

Yields events ``{"event": <type>, "data": {...}}`` with the names and payloads the relay
(``chat/api/chat/relay.py``) already handles. The relay runs this inside the user's own session,
so every tool runs with that user's Frappe permissions.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator

import frappe
from frappe import _
from frappe.utils import add_to_date, now_datetime

from lumen_assistant.chat.approval_policy import undo_values
from lumen_assistant.chat.engine import constants, context, router, tools
from lumen_assistant.chat.engine.events import EVENT_NAMES
from lumen_assistant.chat.engine.providers import get_backup_provider
from lumen_assistant.chat.engine.providers.base import ProviderError, SafetyBlocked
from lumen_assistant.chat.engine.tokens import assemble, gateway, meter, policy, route
from lumen_assistant.utils import code_checks

PAUSE_FORMAT = 3
SESSION_STATE = "Lumen Chat Session State"
_APPROVE = {"approve", "approved", "trust", "session", "always_allow", "yes"}


def _event(name: str, **data) -> dict:
    assert name in EVENT_NAMES, name  # a typo here would be dropped silently by the relay
    return {"event": name, "data": data}


def _token_usage_event_fields(totals: dict) -> dict:
    """Token breakdown keys the relay forwards on ``stream_complete``."""
    keys = (
        "tokens_prompt",
        "tokens_cached",
        "tokens_completion",
        "tokens_thinking",
        "tokens_tool_prompt",
        "is_estimate",
    )
    return {key: totals[key] for key in keys if key in totals}


def _provider_message(error: ProviderError) -> str:
    """What the user is told; the provider's own wording goes to the log."""
    if error.status == 429:
        return _("The model provider is limiting requests right now. Try again in a minute.")
    if error.status in (401, 403):
        return _(
            "The model provider refused the API key. Ask your administrator to check Lumen Chat Settings."
        )
    if error.retryable or (error.status or 0) >= 500:
        return _("The model provider is having problems. Try again shortly.")
    return _("The model could not answer: {0}").format(str(error)[:300])


def _error(message: str, code: str, **extra) -> dict:
    return _event("stream_error", error=message, error_code=code, **extra)


class Turn:
    """State of one turn; ``run()`` and ``resume()`` are generators of relay events."""

    def __init__(
        self,
        provider,
        *,
        session_id: str,
        user: str,
        addendum: str | None,
        page_context: dict | None,
        web_search: bool | None,
        thinking_enabled: bool | None,
        reasoning_effort: str | None,
        approval_mode: str | None,
    ):
        self.provider = provider
        self.session_id = session_id
        self.user = user
        self.addendum = addendum
        self.page_context = page_context or {}
        self.web_search = web_search
        self.thinking_enabled = thinking_enabled
        self.reasoning_effort = reasoning_effort
        self.auto_approve = approval_mode == "auto"
        self.started = time.monotonic()
        self.message_id: str | None = None
        self.model: str | None = None
        self.tier: str = policy.WORK
        self.route_reason: str | None = None
        self.turn_cost = 0.0
        self.chat_cost_before = 0.0
        self.invalid_arguments = 0
        self.escalated = False
        self.on_backup = False
        self.compacted = False
        self.compaction_failed = False
        self.signals: route.Signals | None = None
        self.full_response = ""
        self.turn_contents: list[dict] = []  # this turn's model turns and tool results
        self.loaded: list[str] = []
        self.tool_tokens = 0
        self.iteration = 0
        self.models_used: dict[str, dict] = {}
        self.sources: list[dict] = []
        self.thinking_open = False
        self.tool_calls_log: list[dict] = []

    # ── entry points ─────────────────────────────────────────────────────────

    def run(
        self,
        *,
        message: str | None,
        model_id: str | None,
        attachments: list | None,
        continue_from_message_id: str | None,
    ) -> Iterator[dict]:
        self.message_id = continue_from_message_id or frappe.generate_hash(length=20)
        from lumen_assistant.chat.api.chat import conversation_files

        user_content, has_images = context.user_contents(message, attachments)
        new_files = conversation_files.latest_files(self.session_id, self.user)
        stable, volatile = assemble.split_addendum(self.addendum)
        chat = _chat_row(self.session_id)
        self.signals = route.Signals(
            message=message or "",
            has_attachment=bool(attachments or has_images or new_files),
            has_page=bool(self.page_context),
            effort=self.reasoning_effort,
        )
        decision = route.decide(
            model_id,
            user=self.user,
            signals=self.signals,
            chat_tier=route.sticky_chat_tier(chat.get("model_tier"), self.session_id, self.signals),
        )
        self.tier, self.model, self.route_reason = decision.tier, decision.model, decision.reason
        self.chat_cost_before = chat.get("cost") or 0
        yield _event("stream_start", message_id=self.message_id, model_id=self.model, zero_retention=False)
        try:
            meter.check_rate(self.user)
        except meter.LimitReached as exc:
            yield _error(str(exc), "RATE_LIMITED", retry_after=exc.retry_after)
            return
        if decision.note:
            yield from self._say(_route_note(decision.note))
        yield from self._read_new_files(new_files)
        files_note = conversation_files.conversation_files_addendum(self.session_id, self.user)
        images = [
            {"inline_data": image} for image in conversation_files.latest_images(self.session_id, self.user)
        ]
        self.addendum = stable
        self.current = [user_content]
        if continue_from_message_id:
            self._seed_continue(continue_from_message_id)
        # The date, the page and files change from turn to turn, so they travel with the latest
        # message and leave the start of the request identical.
        preamble = "Today is " + now_datetime().strftime("%A %d %B %Y") + "."
        preamble = "\n\n".join(p for p in (preamble, volatile, files_note.strip()) if p)
        first = self.current[0]
        self.current = [{**first, "parts": [{"text": preamble}, *images, *first["parts"]]}]
        yield from self._loop()

    def _read_new_files(self, files: list) -> Iterator[dict]:
        """Uploads are usually read before the message is sent; show the wait when one is not."""
        from lumen_assistant.chat.engine import file_extract

        unread = []
        for f in files:
            record = file_extract.get(f.name)
            if not record or record.status != "Done":
                unread.append(f)
        if not unread:
            return
        names = [f.file_name for f in unread]
        call_id = f"read-{self.message_id}"
        started = time.monotonic()
        yield _event("tool_call_start", tool_id=call_id, tool_name=tools.READ_FILE, input={"files": names})
        records = [file_extract.extract(f.name) for f in unread]
        ok = all(r.status == "Done" for r in records)
        yield _event(
            "tool_result",
            tool_id=call_id,
            tool_name=tools.READ_FILE,
            result=json.dumps({f.file_name: r.status for f, r in zip(unread, records, strict=True)}),
            status="success" if ok else "error",
            duration_ms=int((time.monotonic() - started) * 1000),
        )

    def resume(self, interrupt_response: list[dict], model_id: str | None) -> Iterator[dict]:
        state = claim_pause(self.session_id)
        if not state:
            yield _error(
                _("This approval has expired or was already answered. Send your message again."),
                "INTERRUPT_EXPIRED",
            )
            return
        self.message_id = state["message_id"]
        self.tier, self.model = state["tier"], state["model"]
        if model_id not in (None, "", constants.AUTO) and model_id in constants.MODELS:
            if policy.may_use_model(self.user, model_id):
                self.model = router.first_available(model_id)
                self.tier = policy.MODEL_TIERS.get(model_id, self.tier)
        self.route_reason = "resume"
        self.addendum = assemble.split_addendum(self.addendum)[0]
        self.turn_cost = state.get("turn_cost", 0.0)
        self.chat_cost_before = state.get("chat_cost_before", 0.0)
        self.current = state["current"]
        self.turn_contents = state["turn_contents"]
        self.loaded = state["loaded"]
        self.tool_tokens = state["tool_tokens"]
        self.iteration = state["iteration"]
        self.full_response = state.get("full_response", "")
        yield _event("stream_start", message_id=self.message_id, model_id=self.model, zero_retention=False)

        answers = {r.get("interruptId"): (r.get("response") or "").lower() for r in interrupt_response or []}
        available = tools.available_tools(self.user)
        results = []
        for call in state["calls"]:
            if call.get("interrupt_id"):
                answer = answers.get(call["interrupt_id"])
                if answer not in _APPROVE:
                    yield _event(
                        "tool_cancelled",
                        tool_id=call["id"],
                        tool_name=call["name"],
                        message=_("Rejected by the user"),
                    )
                    results.append(
                        self._response(call, json.dumps({"error": "The user rejected this action."}))
                    )
                    continue
                if answer in ("trust", "always_allow"):
                    tools.set_tool_preference(self.user, call["name"], "always_allow")
            yield from self._run_tool(call, available, results)
        self.turn_contents.append({"role": "user", "parts": results})
        yield from self._loop(resumed=True)

    # ── the loop ─────────────────────────────────────────────────────────────

    def _seed_continue(self, message_id: str) -> None:
        """A Continue extends an earlier answer: its question becomes ``current`` and its stored
        model turns start ``turn_contents``, followed by the request to go on."""
        row = frappe.db.get_value(
            "Lumen Chat Message",
            {"session_id": self.session_id, "role": "assistant", "message_id": message_id},
            ["content", "provider_turn", "creation"],
            as_dict=True,
        )
        if not row:
            return
        question = frappe.get_all(
            "Lumen Chat Message",
            filters={"session_id": self.session_id, "role": "user", "creation": ["<=", row.creation]},
            fields=["content"],
            order_by="creation desc",
            limit=1,
        )
        if question and question[0].content:
            self.current = [context.text_content("user", question[0].content)]
        self.full_response = row.content or ""
        self.turn_contents = context.provider_turn(row.provider_turn) or (
            [context.text_content("model", row.content)] if row.content else []
        )
        self.turn_contents.append(
            context.text_content(
                "user", "Continue your previous answer exactly where it stopped. Do not repeat it."
            )
        )
        self.turn_contents = assemble.repair_pairs(self.turn_contents)

    def _loop(self, *, resumed: bool = False) -> Iterator[dict]:
        available = tools.available_tools(self.user)
        chat = _chat_row(self.session_id)
        if not resumed:
            initial = tools.initial_tool_names(
                self.user, available, tier=self.tier, message=self.signals.message if self.signals else None
            )
            # A tool loaded earlier in this chat stays, appended, so it is not searched for again.
            kept = [n for n in _json_list(chat.get("loaded_tools")) if n in available]
            self.loaded = list(dict.fromkeys([*initial, *kept]))

        history, summary = context.history(self.session_id, self.message_id)
        older, recent = assemble.split_for_compaction(history)
        if older:
            history, summary = yield from self._compact(older, recent, summary)
        has_files = bool(self.signals and self.signals.has_attachment) or any(
            "file_id" in json.dumps(t, default=str) for t in (*history, self.current)
        )
        history = assemble.replayable(history, self.provider.name)
        system = self._system_prompt(available, refresh=self.compacted)

        while True:
            if self._timed_out():
                yield from self._finish(note=_("Stopped: the turn took too long."))
                return
            limit = policy.turn_cost_limit(self.tier)
            if self.turn_cost >= limit:
                yield _event("routing_notice", code="turn_budget_reached", stop_reason="turn_cost")
                yield from self._finish(
                    note=_(
                        "Stopped: this answer reached its cost limit of ${0}. Here is what I have so far."
                    ).format(f"{limit:.2f}")
                )
                return

            declarations = tools.meta_declarations(include_files=has_files)
            declarations += [tools.declaration(available[n]) for n in self.loaded if n in available]
            try:
                contents, left_out = assemble.fit(
                    tier=self.tier,
                    model=self.model,
                    system=system,
                    declarations=declarations,
                    summary=summary,
                    history=history,
                    current=self.current,
                    this_turn=self.turn_contents,
                )
            except assemble.Overflow:
                # A request that does not fit its tier moves up; it errors only above the top one.
                if (yield from self._escalate("too_large")):
                    continue
                yield _error(
                    _("This message and its attachments are too large. Shorten it or attach less."),
                    "CONTEXT_TOO_LARGE",
                )
                return
            if left_out and self.compaction_failed:
                yield from self._say(_("Note: the oldest messages of this chat were left out to make room."))

            if not policy.sees_images(self.model):
                contents = _without_images(contents, _("[A picture is here, but this model cannot see it.]"))
            call = gateway.Call(
                self.provider,
                purpose="turn",
                user=self.user,
                tier=self.tier,
                model=self.model,
                system=system,
                contents=context.strip_private(contents),
                declarations=declarations,
                thinking=self._thinking(),
                web_search=self._web_search_on(),
                session_id=self.session_id,
                message_id=self.message_id,
                context=self.page_context,
                route_reason=self.route_reason,
                deadline=self.started + constants.TURN_TIMEOUT_SECONDS,
                cancelled=self._cancelled,
                tools_loaded_count=len(self.loaded),
                compacted=self.compacted,
            )
            if self._cancelled():
                yield _event("stream_cancelled", full_response=self.full_response)
                return
            try:
                yield from self._relay(call)
            except SafetyBlocked as exc:
                yield _error(str(exc), "SAFETY_BLOCKED")
                return
            except meter.LimitReached as exc:
                code = "LIMIT_REACHED" if exc.code == "limit_reached" else "RATE_LIMITED"
                yield _error(str(exc), code, retry_after=exc.retry_after)
                return
            except ProviderError as exc:
                self.invalid_arguments += call.invalid_arguments
                if self.invalid_arguments >= 2 and (yield from self._escalate("invalid_tool_arguments")):
                    continue
                if not call.text and (yield from self._use_backup(exc)):
                    history = assemble.replayable(history, self.provider.name)
                    self.turn_contents = assemble.as_plain_text(self.turn_contents)
                    continue
                code = "RATE_LIMITED" if exc.status == 429 else "PROVIDER_ERROR"
                frappe.logger("lumen.engine").warning(f"provider error {exc.status}: {str(exc)[:500]}")
                yield _error(_provider_message(exc), code, retry_after=exc.retry_after)
                return
            if self._cancelled():
                yield _event("stream_cancelled", full_response=self.full_response)
                return

            calls = call.calls
            if call.content and (call.content.get("parts") or calls):
                self.turn_contents.append({**call.content, "_provider": self.provider.name})
            if not calls:
                if call.finish == gateway.LENGTH:
                    if call.text:
                        yield from self._finish(truncated=True)
                    else:
                        yield from self._finish(
                            note=_("The answer was too long and was cut off. Ask for a smaller part.")
                        )
                    return
                if not call.text:
                    if (yield from self._escalate("empty_answer")):
                        continue
                    yield from self._finish(note=_("The model returned no answer. Please try again."))
                    return
                yield from self._finish()
                return

            self.iteration += 1
            steps = policy.max_tool_steps()
            if self.iteration > steps:
                self.turn_contents = assemble.repair_pairs(self.turn_contents)
                up = route.escalate(self.user, self.tier)
                if up:
                    self.tier = up  # the chat starts its next turn one tier up
                yield _event("routing_notice", code="turn_budget_reached", stop_reason="limit_turns")
                yield from self._finish(
                    note=_("Stopped after {0} tool steps. Continue if there is more to do.").format(steps)
                )
                return

            pending, results = [], []
            prefs = tools.tool_preferences(self.user)
            read_only = tools.read_only_map([c["name"] for c in calls if c["name"] in available])
            for item in calls:
                name = item["name"]
                if name in tools.META_TOOLS or name not in available:
                    continue
                if prefs.get(name) == "block":
                    item["blocked"] = True
                    continue
                checks = code_checks.check_call(name, item["args"])
                if checks["errors"]:
                    # Broken code goes back to the model to fix before any card shows (§5.5).
                    item["code_errors"] = checks["errors"]
                    continue
                item["code_warnings"] = checks["warnings"]
                reason = tools.approval_reason(
                    available[name],
                    item["args"],
                    read_only=read_only.get(name, False),
                    preference=prefs.get(name),
                    auto=self.auto_approve,
                )
                if reason and checks["warnings"]:
                    reason["code_warnings"] = checks["warnings"]
                if reason:
                    item["interrupt_id"] = frappe.generate_hash(length=16)
                    item["reason"] = reason
                    pending.append(item)

            if pending:
                yield from self._pause(calls, pending)
                return

            for item in calls:
                yield from self._run_tool(item, available, results)
            self.turn_contents.append({"role": "user", "parts": results})

    # ── one model call ───────────────────────────────────────────────────────

    def _relay(self, call: gateway.Call) -> Iterator[dict]:
        """One gateway call as relay events. Its cost counts towards the turn even when it fails."""
        model = call.model
        try:
            for chunk in call.events():
                kind = chunk["type"]
                if kind == "thinking":
                    self.thinking_open = True
                    yield _event("thinking", content=chunk["text"])
                elif kind == "text":
                    yield from self._close_thinking()
                    self.full_response += chunk["text"]
                    yield _event("stream_chunk", content=chunk["text"])
                elif kind == "grounding":
                    self.sources.extend(chunk["sources"])
                elif kind == "fallback":
                    model = chunk["to"]
                    yield _event(
                        "routing_notice",
                        code="task_model_changed",
                        reason=chunk["reason"],
                        **{"from": chunk["from"], "to": chunk["to"]},
                    )
            yield from self._close_thinking()
        finally:
            self.model = model
            self.turn_cost += call.cost
            totals = self.models_used.setdefault(self.model, {"tokens": 0, "cost": 0.0})
            totals["tokens"] += call.tokens
            totals["cost"] += call.cost

    def _escalate(self, reason: str):
        """Move this turn up one tier, once. Returns False when there is nowhere to go."""
        up = None if self.escalated or policy.classic() else route.escalate(self.user, self.tier)
        if not up:
            return False
        self.escalated = True
        previous, self.tier, self.route_reason = self.model, up, reason
        self.model = policy.tier_model(up, self.provider.name)
        yield _event(
            "routing_notice",
            code="task_model_changed",
            reason=reason,
            **{"from": previous, "to": self.model},
        )
        return True

    def _use_backup(self, error: ProviderError):
        """Carry this turn on with the backup provider after the main one failed, once."""
        outage = error.retryable or error.status in (401, 403)
        backup = None if self.on_backup or not outage else get_backup_provider(self.provider.name)
        if not backup:
            return False
        self.on_backup = True
        previous, self.provider = self.model, backup
        self.model = policy.tier_model(self.tier, backup.name)
        frappe.logger("lumen.engine").warning(f"using backup provider {backup.name}: {str(error)[:500]}")
        yield _event(
            "routing_notice",
            code="task_model_changed",
            reason="backup_provider",
            **{"from": previous, "to": self.model},
        )
        return True

    def _say(self, note: str) -> Iterator[dict]:
        """A line from Lumen itself, shown in the answer, so nothing is changed silently."""
        note = note + "\n\n"
        self.full_response += note
        yield _event("stream_chunk", content=note)

    def _thinking(self) -> str | None:
        if self.provider.own_routing:
            if self.thinking_enabled is False or self.reasoning_effort == "off":
                return "low"
            effort = {"xhigh": "high", "max": "high"}.get(self.reasoning_effort, self.reasoning_effort)
            return effort or policy.TIERS[self.tier].thinking
        requested = self.reasoning_effort
        if requested is None and self.thinking_enabled is not False:
            requested = policy.TIERS[self.tier].thinking
        return router.thinking_level(self.model, requested, self.thinking_enabled)

    def _system_prompt(self, available: dict, *, refresh: bool) -> str:
        include_skills = self.route_reason != "small_talk"
        signature = context.prompt_signature(
            self.user,
            available,
            tools.tool_preferences(self.user),
            self.addendum,
            include_skills=include_skills,
        )
        return context.chat_prompt(
            self.session_id,
            self.user,
            self.addendum,
            (lambda: tools.skills_index(self.user, loaded_tools=self.loaded, tier=self.tier))
            if include_skills
            else (lambda: ""),
            signature=signature,
            refresh=refresh,
        )

    # ── tools ────────────────────────────────────────────────────────────────

    def _response(self, call: dict, text: str) -> dict:
        return {"function_response": {"id": call["id"], "name": call["name"], "response": {"result": text}}}

    def _run_tool(self, call: dict, available: dict, results: list) -> Iterator[dict]:
        name, args = call["name"], call.get("args") or {}
        yield _event("tool_call_start", tool_id=call["id"], tool_name=name, input=args)
        started = time.monotonic()
        pictures: list[dict] = []
        restore: dict | None = None
        if self._cancelled():
            yield _event("tool_cancelled", tool_id=call["id"], tool_name=name, message=_("Stopped"))
            results.append(self._response(call, json.dumps({"error": "Stopped by the user."})))
            return
        if call.get("blocked"):
            status, text = (
                "error",
                json.dumps({"error": _("The user has blocked the tool {0}.").format(name)}),
            )
        elif call.get("code_errors"):
            status, text = (
                "error",
                json.dumps(
                    {
                        "error": _("The code was not saved: fix these problems and call the tool again."),
                        "problems": call["code_errors"],
                    }
                ),
            )
        elif name in (tools.READ_FILE, tools.VIEW_FILE):
            from lumen_assistant.chat.api.chat import conversation_files

            if name == tools.READ_FILE:
                text = conversation_files.read_file(self.session_id, self.user, args)
            else:
                text, pictures = conversation_files.view_file(self.session_id, self.user, args)
            status = "error" if text.startswith('{"error"') else "success"
        elif name == tools.FIND_TOOLS:
            found = tools.find_tools(args.get("query", ""), available, self.loaded)
            self.loaded.extend(found)
            status, text = (
                "success",
                json.dumps({"loaded": found} if found else {"loaded": [], "note": "No match."}),
            )
        elif name == tools.LOAD_SKILL:
            status, text = "success", tools.load_skill(args.get("skill_id", ""))
        elif name == tools.SAVE_MEMORY:
            from lumen_assistant.chat.engine.local import save_memory

            status, text = "success", json.dumps(save_memory(self.user, args.get("content", "")))
        else:
            before = undo_values(args) if name == "update_document" else None
            status, text = tools.execute(name, args, available)
            if before is not None and status == "success":
                after = undo_values(args)
                if after is not None and after != before:
                    restore = {"before": before, "after": after}
        if call.get("code_warnings") and status == "success":
            text += "\n" + json.dumps({"code_warnings": call["code_warnings"]})
        text, added = assemble.cap_tool_result(text, self.tool_tokens)
        self.tool_tokens += added
        duration = int((time.monotonic() - started) * 1000)
        self.tool_calls_log.append({"id": call["id"], "name": name, "input": args, "status": status})
        yield _event(
            "tool_result",
            tool_id=call["id"],
            tool_name=name,
            result=text,
            status=status,
            duration_ms=duration,
        )
        if status == "success":
            change = _change_from(name, args, text, restore)
            if change:
                yield _event("changes_made", changes=[change])
        results.append(self._response(call, text))
        results.extend(pictures)

    # ── pause / finish ───────────────────────────────────────────────────────

    def _pause(self, calls: list[dict], pending: list[dict]) -> Iterator[dict]:
        expires = add_to_date(now_datetime(), seconds=constants.INTERRUPT_TTL_SECONDS)
        events = []
        for call in pending:
            data = {
                "tool_id": call["id"],
                "tool_name": call["name"],
                "input": call["args"],
                "interrupts": [{"id": call["interrupt_id"], "reason": call["reason"]}],
                "expires_at": expires.isoformat(),
            }
            events.append(data)
        save_pause(
            self.session_id,
            self.user,
            {
                "message_id": self.message_id,
                "model": self.model,
                "tier": self.tier,
                "turn_cost": self.turn_cost,
                "chat_cost_before": self.chat_cost_before,
                # References, not bytes: a picture can be read again with view_file.
                "current": _without_images(self.current),
                "turn_contents": self.turn_contents,
                "loaded": self.loaded,
                "tool_tokens": self.tool_tokens,
                "iteration": self.iteration,
                "full_response": self.full_response,
                "calls": calls,
                "events": events,
                "expires_at": expires.isoformat(),
            },
        )
        self._remember_chat()
        totals = self._store_provider_turn()
        for data in events:
            yield _event("approval_required", **data)
        yield _event(
            "stream_complete",
            full_response=self.full_response,
            model=self.model,
            model_breakdown=self._breakdown(),
            interrupted=True,
            pending_interrupts=[c["interrupt_id"] for c in pending],
            tokens_used=totals.get("tokens_total", 0),
            cost=totals.get("cost", 0),
            **_token_usage_event_fields(totals),
        )

    def _finish(self, note: str | None = None, *, truncated: bool = False) -> Iterator[dict]:
        yield from self._close_thinking()
        if note:
            note = ("\n\n" if self.full_response else "") + note
            self.full_response += note
            yield _event("stream_chunk", content=note)
        warn = policy.chat_cost_warning()
        if self.chat_cost_before < warn <= self.chat_cost_before + self.turn_cost:
            yield _event("routing_notice", code="chat_cost_warning")
            yield from self._say_after(
                _("This chat has now cost more than ${0}. A new chat will be cheaper.").format(f"{warn:.2f}")
            )
        if self.sources:
            yield from self._emit_sources()
        replies = [] if truncated else self._suggested_replies()
        if replies:
            yield _event("suggested_replies", replies=replies)
        self._remember_chat()
        totals = self._store_provider_turn()
        done = {
            "full_response": self.full_response,
            "model": self.model,
            "model_breakdown": self._breakdown(),
            # The whole message so far (every resume cycle), as stored on its row.
            "tokens_used": totals.get("tokens_total", 0),
            "cost": totals.get("cost", 0),
            **_token_usage_event_fields(totals),
        }
        if truncated:
            done["truncated"] = True  # the client offers Continue
        yield _event("stream_complete", **done)

    def _say_after(self, note: str) -> Iterator[dict]:
        note = "\n\n" + note
        self.full_response += note
        yield _event("stream_chunk", content=note)

    def _remember_chat(self) -> None:
        """The tier and tools this chat has reached, for its next turn."""
        if self.signals:
            route.update_fast_streak(self.session_id, self.signals)
        frappe.db.set_value(
            "Lumen Chat Conversation",
            {"session_id": self.session_id},
            {"model_tier": self.tier, "loaded_tools": json.dumps(self.loaded)},
            update_modified=False,
        )

    def _emit_sources(self) -> Iterator[dict]:
        seen, items = set(), []
        for src in self.sources:
            if src["url"] in seen:
                continue
            seen.add(src["url"])
            items.append(
                {
                    "n": len(items) + 1,
                    "document_name": src["title"],
                    "document_type": "web",
                    "url": src["url"],
                }
            )
        # The footer shows only when the answer cites [N]; Gemini cites through metadata, not text.
        marker = "\n\n" + " ".join(f"[{i['n']}]" for i in items)
        self.full_response += marker
        yield _event("stream_chunk", content=marker)
        yield _event("sources", sources=items, message_id=self.message_id)

    def _close_thinking(self) -> Iterator[dict]:
        if self.thinking_open:
            self.thinking_open = False
            yield _event("thinking_complete")

    def _breakdown(self) -> list[dict] | None:
        if len(self.models_used) < 2:
            return None
        return [
            # The relay merges rows by model_id and sums credits (here: USD cost) across cycles.
            {"model_id": m, "tokens": v["tokens"], "credits": round(v["cost"], 6)}
            for m, v in self.models_used.items()
        ]

    def _store_provider_turn(self) -> dict:
        """Keep this turn's exact Gemini contents and its token totals on the assistant row."""
        row = frappe.db.get_value(
            "Lumen Chat Message",
            {"session_id": self.session_id, "role": "assistant", "message_id": self.message_id},
            "name",
        )
        totals = meter.message_totals(self.message_id, include_all_purposes=True)
        if not row:
            return totals
        row_tokens = {
            k: totals[k]
            for k in (
                "tokens_prompt",
                "tokens_cached",
                "tokens_completion",
                "tokens_thinking",
                "tokens_total",
                "cost",
            )
            if k in totals
        }
        frappe.db.set_value(
            "Lumen Chat Message",
            row,
            {
                **row_tokens,
                "provider_model": self.model,
                "provider_turn": json.dumps(self.turn_contents, ensure_ascii=False),
            },
            update_modified=False,
        )
        return totals

    def _suggested_replies(self) -> list[str]:
        if not policy.suggested_replies() or len(self.full_response) < 40:
            return []
        prompt = (
            "Suggest up to 3 short replies (max 8 words each) the user might send next to this assistant answer. "
            "Answer with a JSON array of strings only.\n\nAnswer:\n" + self.full_response[-4000:]
        )
        try:
            text = gateway.short(
                "suggestion",
                user=self.user,
                prompt=prompt,
                session_id=self.session_id,
                message_id=self.message_id,
                provider=self.provider,
            )
            start, end = text.find("["), text.rfind("]")
            replies = json.loads(text[start : end + 1]) if start >= 0 and end > start else []
            return [r for r in replies if isinstance(r, str)][:3]
        except Exception:
            return []

    def _compact(self, older: list, recent: list, summary: str | None):
        """Summarise ``older`` into the conversation's summary. When that is not possible, ``older``
        is dropped from the request, the user is told, and ``recent`` is kept."""
        prompt = assemble.summary_prompt(older, summary)
        try:
            text = gateway.short(
                "compaction",
                user=self.user,
                prompt=prompt,
                session_id=self.session_id,
                message_id=self.message_id,
                provider=self.provider,
            )
        except (ProviderError, meter.LimitReached):
            self.compaction_failed = True
            yield from self._compact_failed_notice()
            return recent, summary
        if not text:
            self.compaction_failed = True
            yield from self._compact_failed_notice()
            return recent, summary
        last_covered = _last_message_name_before(self.session_id, len(older))
        frappe.db.set_value(
            "Lumen Chat Conversation",
            {"session_id": self.session_id},
            {"history_summary": text, "summary_upto_message": last_covered},
            update_modified=False,
        )
        self.compacted = True  # the cache is rebuilt anyway, so the user block is refreshed too
        self._step_down()
        yield _event(
            "context_summarized",
            message=_("Earlier messages were summarised to keep the chat within limits."),
        )
        return recent, text

    def _compact_failed_notice(self) -> Iterator[dict]:
        yield _event(
            "context_summarized",
            message=_(
                "Could not summarise earlier messages; the oldest parts were left out to stay within limits."
            ),
        )

    def _step_down(self) -> None:
        """A chat held on a higher tier may come down after compaction: its cache starts over."""
        if self.route_reason != "chat_tier" or self.signals is None:
            return
        decision = route.decide(None, user=self.user, signals=self.signals, chat_tier=None)
        self.tier, self.model, self.route_reason = decision.tier, decision.model, decision.reason

    # ── helpers ──────────────────────────────────────────────────────────────

    def _web_search_on(self) -> bool:
        if self.web_search is False:
            return False
        return bool(frappe.db.get_single_value("Lumen Chat Settings", "enable_web_search"))

    def _cancelled(self) -> bool:
        from lumen_assistant.chat.api.chat.cancel import is_cancelled

        return is_cancelled(self.session_id)

    def _timed_out(self) -> bool:
        return time.monotonic() - self.started > constants.TURN_TIMEOUT_SECONDS


def _change_from(tool_name: str, args: dict, result_text: str, restore: dict | None = None) -> dict | None:
    """A change for the Undo list from a create/update tool's result."""
    if tool_name not in ("create_document", "update_document"):
        return None
    try:
        result = json.loads(result_text)
    except ValueError:
        result = {}
    doctype = args.get("doctype") or (result.get("doctype") if isinstance(result, dict) else None)
    name = (result.get("name") if isinstance(result, dict) else None) or args.get("name")
    if not (isinstance(doctype, str) and isinstance(name, str)):
        return None
    change = {"doctype": doctype, "name": name, "action": "create", "undo": "delete"}
    if tool_name == "update_document":
        change.update(action="update", undo=None)
        if restore:
            change.update(restore, undo="restore")
    return change


def _last_message_name_before(session_id: str, turn_count: int) -> str | None:
    """Name of the last row of the first ``turn_count`` turns not yet covered by the summary."""
    conv = _chat_row(session_id)
    rows = frappe.get_all(
        "Lumen Chat Message",
        filters={"session_id": session_id, "role": ["in", ["user", "assistant"]]},
        fields=["name", "role"],
        order_by="creation asc, idx asc",
    )
    names = [r.name for r in rows]
    if conv.get("summary_upto_message") in names:
        rows = rows[names.index(conv["summary_upto_message"]) + 1 :]
    turns, previous, last = 0, None, None
    for row in rows:
        # Consecutive user rows are one turn, as in ``context.history``.
        if row.role == "user" and previous != "user":
            turns += 1
            if turns > turn_count:
                break
        previous, last = row.role, row.name
    return last


def _chat_row(session_id: str) -> dict:
    return (
        frappe.db.get_value(
            "Lumen Chat Conversation",
            {"session_id": session_id},
            ["model_tier", "loaded_tools", "cost", "summary_upto_message"],
            as_dict=True,
        )
        or {}
    )


def _json_list(raw) -> list:
    try:
        value = json.loads(raw) if raw else []
    except ValueError:
        return []
    return value if isinstance(value, list) else []


def _without_images(contents: list[dict], text: str | None = None) -> list[dict]:
    note = {"text": text or "[A picture was attached here. Call view_file to see it again.]"}
    return [
        {**c, "parts": [note if p.get("inline_data") else p for p in c.get("parts") or []]} for c in contents
    ]


def _route_note(code: str) -> str:
    if code == "model_not_allowed":
        return _("Note: your role cannot use the model you picked, so another one is answering.")
    return _("Note: your role cannot use the Deep tier, so the standard one is answering.")


# ── Pause state in Lumen Chat Session State ────────────────────────────────────


def save_pause(session_id: str, user: str, state: dict) -> None:
    from lumen_assistant.chat.doctype.lumen_chat_session_state.lumen_chat_session_state import (
        LumenChatSessionState,
    )

    LumenChatSessionState.upsert(
        session_id,
        user,
        {"blob": json.dumps(state, default=str), "sig": None, "format_version": PAUSE_FORMAT},
        has_pending_interrupt=True,
    )


def claim_pause(session_id: str) -> dict | None:
    """Take the pause for one resume. The row is locked while it is read and cleared, so a double
    click or a second tab finds nothing and the approved action cannot run twice."""
    state = load_pause(session_id, for_update=True)
    if state:
        clear_pause(session_id)
        # nosemgrep: frappe-manual-commit -- releases the lock and keeps the claim if the turn fails.
        frappe.db.commit()
    return state


def load_pause(session_id: str, *, for_update: bool = False) -> dict | None:
    row = frappe.db.get_value(
        SESSION_STATE,
        {"session_id": session_id},
        ["state_blob", "format_version", "has_pending_interrupt"],
        as_dict=True,
        for_update=for_update,
    )
    if not row or not row.has_pending_interrupt or row.format_version != PAUSE_FORMAT or not row.state_blob:
        return None
    try:
        state = json.loads(row.state_blob)
    except ValueError:
        return None
    if state.get("expires_at") and frappe.utils.get_datetime(state["expires_at"]) < now_datetime():
        clear_pause(session_id)
        return None
    return state


def clear_pause(session_id: str) -> None:
    name = frappe.db.exists(SESSION_STATE, {"session_id": session_id})
    if name:
        frappe.db.set_value(SESSION_STATE, name, {"has_pending_interrupt": 0, "state_blob": None})


def pending_interrupt(session_id: str) -> dict:
    state = load_pause(session_id)
    if not state or not state.get("events"):
        return {"pending": False}
    return {
        "pending": True,
        "event": state["events"][0],
        "events": state["events"],
        "expires_at": state.get("expires_at"),
    }
