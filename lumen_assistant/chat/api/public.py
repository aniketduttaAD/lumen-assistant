# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Plug-and-play chat API for portal customers and staff. Always client_type api.

Callers: HTTP /api/method/lumen_assistant.chat.api.public.whoami and sibling methods.
No existing facade wraps chat with caller profile. Reads sessions/history; writes via send_message.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import frappe
from frappe import _

from lumen_assistant.chat.caller_profile import resolve
from lumen_assistant.chat.gate import assert_chat_access
from lumen_assistant.chat.request_id import bind


def _ready() -> None:
    assert_chat_access()
    bind()


@frappe.whitelist(methods=["GET"])
def whoami() -> dict:
    _ready()
    profile = resolve()
    return {
        "mode": profile["mode"],
        "display_name": profile["display_name"],
        "user_type": profile["user_type"],
        "customers": profile["customers"],
        "can_create_orders": profile["can_create_orders"],
        "request_id": bind(),
    }


@frappe.whitelist(methods=["POST"])
def create_session() -> dict:
    _ready()
    from lumen_assistant.chat.api.chat.sessions import create_session as _create

    return _create()


@frappe.whitelist(methods=["GET"])
def list_sessions(limit: int = 20, offset: int = 0) -> list:
    _ready()
    from lumen_assistant.chat.api.chat.sessions import get_user_sessions

    return get_user_sessions(limit=limit, offset=offset)


@frappe.whitelist(methods=["POST"])
def send_message(
    session_id: str, message: str, attachments: str | None = None, file_urls: str | None = None
) -> dict:
    _ready()
    from lumen_assistant.chat.api.chat.messages import send_message as _send

    return _send(
        session_id=session_id,
        message=message,
        attachments=attachments,
        file_urls=file_urls,
        client_type="api",
    )


@frappe.whitelist(methods=["GET"])
def poll_turn(session_id: str) -> dict:
    _ready()
    from lumen_assistant.chat.api.chat.hitl import get_pending_interrupt
    from lumen_assistant.chat.api.chat.live_turn import get_live_turn
    from lumen_assistant.chat.api.chat.messages import _assert_session_owner

    _assert_session_owner(session_id)
    live = get_live_turn(session_id)
    pending = get_pending_interrupt(session_id)
    quality = "high"
    if live and (live.get("stale") or live.get("errored") or live.get("data_quality") == "low"):
        quality = "low"
    blocks = (live or {}).get("blocks") if live else None
    if not blocks:
        from lumen_assistant.chat.api.chat.sessions import get_session_history

        history = get_session_history(session_id, limit=5, offset=0)
        last = (history.get("messages") or [None])[-1] if history.get("messages") else None
        blocks = (last or {}).get("blocks") if isinstance(last, dict) else None
        if last and (last.get("errored") or last.get("aborted")):
            quality = "low"
    return {
        "live": live,
        "pending": pending,
        "blocks": blocks,
        "done": not live or bool(live.get("stale")),
        "data_quality": quality,
        "request_id": bind(),
    }


@frappe.whitelist(methods=["GET"])
def get_history(session_id: str, limit: int = 30, offset: int = 0) -> dict:
    _ready()
    from lumen_assistant.chat.api.chat.sessions import get_session_history

    history = get_session_history(session_id, limit=limit, offset=offset)
    messages = history.get("messages") or []
    low = any(row.get("errored") or row.get("aborted") for row in messages if isinstance(row, dict))
    history["data_quality"] = "low" if low else "high"
    history["request_id"] = bind()
    return history


@frappe.whitelist(methods=["POST"])
def approve(session_id: str, interrupt_id: str) -> dict:
    _ready()
    return _resume(session_id, interrupt_id, "approve")


@frappe.whitelist(methods=["POST"])
def reject(session_id: str, interrupt_id: str) -> dict:
    _ready()
    return _resume(session_id, interrupt_id, "rejected")


@frappe.whitelist(methods=["POST"])
def cancel(session_id: str, message_id: str | None = None) -> dict:
    _ready()
    from lumen_assistant.chat.api.chat.cancel import cancel_stream

    return cancel_stream(session_id, message_id=message_id)


def _resume(session_id: str, interrupt_id: str, response: str) -> dict:
    import json

    from lumen_assistant.chat.api.chat.messages import resume_interrupt

    if not interrupt_id:
        frappe.throw(_("interrupt_id is required"))
    return resume_interrupt(
        session_id=session_id,
        interrupt_response=json.dumps([{"interruptId": interrupt_id, "response": response}]),
        client_type="api",
    )
