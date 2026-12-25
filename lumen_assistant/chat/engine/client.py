# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""The in-site chat backend. Same call surface the relay used on the old hosted SDK client, so the
relay, HITL and cancel code paths stay as they were."""

from __future__ import annotations

from collections.abc import Iterator

import frappe

from lumen_assistant.chat.engine import agent, router
from lumen_assistant.chat.engine.providers import get_provider


class LocalAssistantEngine:
    def stream_chat(
        self,
        session_id: str,
        message: str | None,
        user_id: str | None = None,
        context: dict | None = None,
        model_id: str | None = None,
        attachments: list | None = None,
        system_prompt_addendum: str | None = None,
        *,
        client_type: str | None = None,
        session_state=None,
        continue_from_message_id: str | None = None,
        message_id: str | None = None,
        interrupt_response: list | None = None,
        web_search: bool | None = None,
        thinking_enabled: bool | None = None,
        reasoning_effort: str | None = None,
        confirm_low_balance=None,
        approval_mode: str | None = None,
    ) -> Iterator[dict]:
        """Relay events for one turn, or for the resume of a paused one.

        ``user_id`` is the relay's chat identity (an email); the turn runs as the Frappe
        session user the relay has already switched to, so tool permissions are that user's.
        ``session_state``, ``client_type`` and ``confirm_low_balance`` were hosted-service concerns.
        """
        # Callers: chat/api/chat/relay.py stream_chat. Browser tools read frappe.local.ar_client_type. User instruction: Implement the plan as specified.
        frappe.local.ar_client_type = client_type or "api"
        turn = agent.Turn(
            get_provider(),
            session_id=session_id,
            user=frappe.session.user,
            addendum=system_prompt_addendum,
            page_context=context,
            web_search=web_search,
            thinking_enabled=thinking_enabled,
            reasoning_effort=reasoning_effort,
            approval_mode=approval_mode,
            client_type=client_type,
        )
        if interrupt_response is not None:
            return turn.resume(interrupt_response, model_id)
        return turn.run(
            message=message,
            model_id=model_id,
            attachments=attachments,
            continue_from_message_id=continue_from_message_id,
        )

    def get_pending_interrupt(self, session_id: str, user_id: str | None = None, **_) -> dict:
        return agent.pending_interrupt(session_id)

    def cancel_session(self, session_id: str, user_id: str | None = None, **_) -> dict:
        agent.clear_pause(session_id)
        return {"success": True}

    def list_available_models(self, user_id: str | None = None, **_) -> dict:
        return router.list_models()

    def set_preferred_model(self, user_id: str | None = None, model_id: str | None = None, **_) -> dict:
        router.set_preferred_model(frappe.session.user, model_id)
        return {"success": True, "model_id": model_id}
