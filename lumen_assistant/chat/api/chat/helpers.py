# Lumen Assistant - Chat Internal Helpers
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Internal helpers shared by messaging and Lumen Chat relay paths.

None of these are whitelisted endpoints — they're called from the
streaming background-thread relay and the send/resume request handlers.
"""

from __future__ import annotations

import json

import frappe

from lumen_assistant.chat.api.chat import live_turn, turn_observers


def _is_processing_restricted(user: str | None = None) -> bool:
    """Lumen-M15: return True when the user has set GDPR Art. 18 restriction.

    Reads the local mirror on Lumen User Preferences (kept in sync by
    ``privacy.restrict_my_processing``). Defaults to False (persist normally)
    when the preferences row doesn't exist or the column hasn't been migrated
    yet — fail-open is the right call here because the alternative is to
    silently drop chat history for every user on upgrade day.
    """
    user = user or frappe.session.user
    if not user or user == "Guest":
        return False
    try:
        flag = frappe.db.get_value("Lumen Chat User Preferences", user, "processing_restricted")
        return bool(flag)
    except Exception:
        return False


def _emit_socket_event(session_id, data):
    """Emit a Socket.IO event scoped to a single session room.

    Clients (widget + SPA) join the matching ``task_progress:<id>`` room via
    Frappe's ``task_subscribe`` socket event when they start a session, so
    events for one tab/conversation never reach other tabs the same user has
    open. We pass ``room=`` directly (rather than ``task_id=``) because it is
    more explicit about scoping — these aren't real background tasks.

    From a relay thread, the event is numbered with its turn and folded into the
    live snapshot (``live_turn``), so a surface that joins mid-turn can catch up.
    """
    live = live_turn.current(session_id)
    if live is not None:
        live.stamp(data)
    try:
        frappe.publish_realtime(
            event="lumen_message_stream",
            message=data,
            room=f"task_progress:{session_id}",
            after_commit=False,
        )
    except Exception as e:
        frappe.log_error(title="Lumen Socket Error", message=f"Error emitting socket event: {e!s}")
    if live is not None:
        live.record(data)
    turn_observers.notify(session_id, data)


def _log_stream_error_detail(data: dict) -> None:
    """Record that a stream_error happened, without cloud-service internals.

    The upstream payload may include ``_detail`` (raw exception text). That
    string is stripped here so it never reaches the SPA *or* the tenant
    Error Log — legacy hosted table names are a leak. The
    friendly ``error`` field is what users see; Error Log keeps only the
    stable ``error_code``.
    """
    had_detail = "_detail" in data
    data.pop("_detail", None)
    if not had_detail:
        return
    code = data.get("error_code", "UNKNOWN")
    from .._helpers import _log, _summarize_stream_error_for_log

    _log(
        title=f"Lumen Chat stream error: {code}",
        detail=_summarize_stream_error_for_log(code),
    )


def _attach_files_to_message(file_urls: list[str], message_name: str) -> int:
    """Link composer uploads to the persisted user message. Returns the count linked.

    Ownership scoping is the security boundary here: ``get_all`` bypasses
    permissions, so without ``owner`` any caller could name an arbitrary private
    ``file_url`` and have its text read into the prompt.

    Clearing ``lumen_pending_chat_attachment`` is what takes the file out of the
    orphan sweep's reach — uploads are flagged on selection, not on send.

    Only a pending upload is linked, one per URL. Frappe content-addresses uploads, so a
    receipt sent again shares its file_url with the copy already linked to an earlier
    message; matching on the URL alone moved that copy out of its own conversation.
    """
    pending = frappe.get_all(
        "File",
        filters={
            "file_url": ["in", file_urls],
            "owner": frappe.session.user,
            "lumen_pending_chat_attachment": 1,
        },
        fields=["name", "file_url"],
        order_by="creation desc",
        limit=0,
    )
    # Newest first: the latest upload of each URL is the one the composer just made.
    latest = {}
    for f in pending:
        latest.setdefault(f.file_url, f)

    linked = 0
    for file_doc in latest.values():
        try:
            frappe.db.set_value(
                "File",
                file_doc.name,
                {
                    "attached_to_doctype": "Lumen Chat Message",
                    "attached_to_name": message_name,
                    "lumen_pending_chat_attachment": 0,
                },
                update_modified=False,
            )
            linked += 1
        except Exception as e:
            frappe.log_error(
                title="Lumen File Attachment Error",
                message=f"Error attaching file {file_doc.file_url}: {e!s}",
            )
    return linked


def _release_message_files(message_name: str) -> None:
    """Hand a message's uploads back to the composer, pending again, so a re-send can link them.

    Deleting the message would otherwise delete its attached files with it. Their creation
    restarts because the orphan sweep ages pending uploads by it.
    """
    for name in frappe.get_all(
        "File",
        filters={"attached_to_doctype": "Lumen Chat Message", "attached_to_name": message_name},
        pluck="name",
    ):
        frappe.db.set_value(
            "File",
            name,
            {
                "attached_to_doctype": None,
                "attached_to_name": None,
                "lumen_pending_chat_attachment": 1,
                "creation": frappe.utils.now(),
            },
            update_modified=False,
        )


def _find_assistant_msg_by_message_id(session_id: str, message_id: str) -> str | None:
    """Find the Lumen Message row for a specific assistant turn, keyed on Lumen Chat's message_id.

    message_id is Lumen Chat's per-turn identifier and stays stable across HITL
    interrupt/resume cycles within the same turn (Lumen Chat reuses it). This
    avoids the "find most recent assistant row" trap that appended resume
    output to the wrong turn after a prior completed turn's row became the
    most recent. Returns the Lumen Message `name` or None.
    """
    if not message_id:
        return None
    return frappe.db.get_value(
        "Lumen Chat Message",
        {"session_id": session_id, "role": "assistant", "message_id": message_id},
        "name",
    )


def _parse_turn_blocks(blocks_json: str | None) -> list[dict]:
    """Parse a Lumen Chat Message row's ``blocks`` column into a list.

    Shared by :func:`_load_turn_blocks` (which fetches the row itself) and any
    caller that already has ``blocks`` from its own query — the main relay
    reads a Continue's row once, ``blocks`` included, rather than fetching it
    again through a second query.
    """
    if not blocks_json:
        return []
    try:
        blocks = json.loads(blocks_json)
    except (ValueError, TypeError):
        return []
    return blocks if isinstance(blocks, list) else []


def _load_turn_blocks(session_id: str, message_id: str | None) -> list[dict]:
    """The persisted blocks of one assistant turn, keyed on Lumen Chat's message_id.

    Used to seed a BlockBuilder when a turn continues on its existing row (a
    HITL resume). Never falls back to "the last assistant row" — that is
    what once wrote resume output onto the wrong turn.
    """
    if not message_id:
        return []
    row = frappe.db.get_value(
        "Lumen Chat Message",
        {"session_id": session_id, "role": "assistant", "message_id": message_id},
        "blocks",
        as_dict=True,
    )
    if not row:
        return []
    return _parse_turn_blocks(row.blocks)


def _ensure_assistant_msg(session_id: str, message_id: str, context: dict | None = None) -> str | None:
    """Create the assistant Lumen Message row early so resumes can find it by message_id.

    Called on ``stream_start`` in ``_relay_lumen_stream``. The row begins with
    empty content and is updated in place when ``stream_complete`` fires
    (even if the stream ends with ``interrupted=True``, a row exists for
    the next resume to find). Idempotent — returns an existing row if one
    is already keyed on this message_id.
    """
    if not message_id:
        return None

    existing = _find_assistant_msg_by_message_id(session_id, message_id)
    if existing:
        return existing

    try:
        from lumen_assistant.chat.doctype.lumen_chat_message.lumen_chat_message import (
            LumenChatMessage,
        )

        msg = LumenChatMessage.create_message(
            session_id=session_id,
            role="assistant",
            content="",
            context=context,
        )
        if msg and message_id:
            frappe.db.set_value("Lumen Chat Message", msg.name, "message_id", message_id)
            frappe.db.commit()  # nosemgrep: frappe-manual-commit — background thread / streaming context (not a request handler), explicit commit required to flush progress to DB.
            return msg.name
    except Exception as e:
        frappe.log_error(title="Lumen Log Error", message=f"Error ensuring assistant message row: {e!s}")
    return None


def _log_conversation(
    session_id,
    message,
    response,
    model,
    context,
    tool_calls=None,
    message_id=None,
    blocks=None,
    credits=None,
    model_breakdown=None,
    routing=None,
):
    """Log assistant response as a Lumen Message, including tool calls and blocks snapshot."""
    # Lumen-M15: when processing is restricted, don't persist the assistant
    # turn either. The resume/interrupt paths already tolerate a missing row.
    # Resolve the session owner via any existing Lumen Message for this session;
    # if the user stream never persisted one (also due to M15) we fall back to
    # ``frappe.session.user`` which is correct inside the streaming thread
    # because Frappe re-binds it from ``user`` argument.
    try:
        owner = (
            frappe.db.get_value(
                "Lumen Chat Message",
                {"session_id": session_id},
                "user",
            )
            or frappe.session.user
        )
        if _is_processing_restricted(owner):
            return
    except Exception:
        # Never let the consent check crash the logger.
        pass

    try:
        import json as json_module

        from lumen_assistant.chat.doctype.lumen_chat_message.lumen_chat_message import (
            LumenChatMessage,
        )

        llm_metadata = {
            # Real model only; empty when unknown (UI hides the chip). Never the
            # old "ar-agent" placeholder.
            "model": model or None,
        }

        msg = LumenChatMessage.create_message(
            session_id=session_id,
            role="assistant",
            content=response,
            context=context,
            llm_metadata=llm_metadata,
        )

        if msg:
            updates = {}
            if tool_calls:
                updates["tool_calls"] = json_module.dumps(tool_calls)
            if message_id:
                updates["message_id"] = message_id
            if blocks:
                updates["blocks"] = json_module.dumps(blocks)
            if model_breakdown:
                updates["model_breakdown"] = json_module.dumps(model_breakdown)
            if routing:
                updates["routing"] = json_module.dumps(routing)
            if updates:
                for field, value in updates.items():
                    frappe.db.set_value("Lumen Chat Message", msg.name, field, value)

        frappe.db.commit()  # nosemgrep: frappe-manual-commit — background thread / streaming context (not a request handler), explicit commit required to flush progress to DB.

    except Exception as e:
        frappe.log_error(title="Lumen Log Error", message=f"Error logging conversation: {e!s}")
