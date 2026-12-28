# Lumen Assistant - Chat Sessions API
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Session lifecycle endpoints — list, history, archive, continue."""

from __future__ import annotations

import re

import frappe
from frappe import _

from lumen_assistant.chat.doctype.lumen_chat_conversation.lumen_chat_conversation import (
    LumenChatConversation,
)
from lumen_assistant.chat.doctype.lumen_chat_project.lumen_chat_project import (
    TITLE_MAX_LENGTH,
    LumenChatProject,
)
from lumen_assistant.chat.doctype.lumen_chat_session_state.lumen_chat_session_state import (
    LumenChatSessionState,
)

from .._helpers import _safe_error
from .._untrusted import wrap_untrusted
from .fuzzy import rank, snippet

SEARCH_MIN_LENGTH = 2
# The most rows one search reads into Python for ranking.
SEARCH_SCAN_LIMIT = 5000


def _matching_rows(doctype: str, filters: dict, field: str, term: str, **query) -> list:
    """Rows that may match ``term``, narrowed by the database.

    The database finds rows holding every word. Only when there are none is the latest window
    read for near-word (typo) matches, which SQL cannot do.
    """
    needle = " ".join(term.split())
    words = [needle] if re.search(r"[^\w\s]", needle) else needle.split()
    # "%" and "_" in a word stay wildcards: that only widens the set, and ranking matches them exactly.
    narrowed = [[field, "like", f"%{word}%"] for word in words]
    base = [[key, *value] if isinstance(value, list) else [key, "=", value] for key, value in filters.items()]
    rows = frappe.get_all(doctype, filters=base + narrowed, limit_page_length=SEARCH_SCAN_LIMIT, **query)
    return rows or frappe.get_all(doctype, filters=base, limit_page_length=SEARCH_SCAN_LIMIT, **query)


def _search_scores(user: str, archived: int, project: str | None, term: str) -> dict[str, float]:
    """Best score per session id whose title or message text matches ``term``, newest rows first."""
    filters = {"user": user, "is_archived": archived}
    titles = frappe.get_all(
        "Lumen Chat Conversation",
        filters={**filters, "project": project} if project else filters,
        fields=["name as session_id", "title as content"],
        order_by="last_activity desc",
        limit_page_length=SEARCH_SCAN_LIMIT,
    )
    messages = _matching_rows(
        "Lumen Chat Message",
        filters,
        "content",
        term,
        fields=["session_id", "content"],
        order_by="creation desc",
    )
    rows = titles + messages
    scores: dict[str, float] = {}
    for row, score in zip(rows, rank(term, [r.content for r in rows]), strict=True):
        if score > scores.get(row.session_id, 0):
            scores[row.session_id] = score
    return scores


def _list_conversations(
    archived: int, limit: int, offset: int = 0, project: str | None = None, search: str | None = None
) -> list[dict]:
    """The caller's conversations, newest activity first, in the sidebar's row shape."""
    user = frappe.session.user
    limit = max(1, min(int(limit), 100))
    offset = max(0, int(offset))
    filters = {"user": user, "is_archived": archived}
    if project:
        filters["project"] = project
    term = (search or "").strip()
    if len(term) >= SEARCH_MIN_LENGTH:
        scores = _search_scores(user, archived, project, term)
        if not scores:
            return []
        filters["name"] = ["in", list(scores)]
        rows = _conversation_rows(filters, archived, user, len(scores), 0)
        # Stable sort: newest first among equally good matches.
        rows.sort(key=lambda r: -scores[r["session_id"]])
        return rows[offset : offset + limit]

    return _conversation_rows(filters, archived, user, limit, offset)


def conversation_row(session_id: str) -> dict | None:
    """The caller's one conversation in the sidebar's row shape; None when there is no row."""
    rows = _conversation_rows({"name": session_id, "user": frappe.session.user}, 0, frappe.session.user, 1, 0)
    return rows[0] if rows else None


def _conversation_rows(filters: dict, archived: int, user: str, limit: int, offset: int) -> list[dict]:
    rows = frappe.get_list(
        "Lumen Chat Conversation",
        filters=filters,
        fields=[
            "name as session_id",
            "title",
            "title_is_custom",
            "project",
            "started",
            "last_activity",
            "message_count",
        ],
        order_by="last_activity desc, name desc",
        limit_start=offset,
        limit_page_length=limit,
    )
    project_titles = (
        dict(
            frappe.get_list(
                "Lumen Chat Project",
                filters={"name": ["in", list({r.project for r in rows if r.project})], "user": user},
                fields=["name", "title"],
                as_list=True,
            )
        )
        if any(r.project for r in rows)
        else {}
    )
    fallback = _("Archived conversation") if archived else _("New conversation")
    for row in rows:
        row["preview"] = row.title or fallback
        row["title_is_custom"] = bool(row.title_is_custom)
        row["project_title"] = project_titles.get(row.project)
    return rows


@frappe.whitelist(methods=["GET"])
def get_session_history(session_id: str, limit: int = 30, offset: int = 0) -> dict:
    """
    Get messages for a session with pagination.

    Reads from the local Lumen Chat Message rows, which are authoritative under
    the stateless default (and a stateful app still mirrors every turn locally).
    Returns most recent messages (ordered chronologically), with has_more flag
    for pagination.

    Args:
            session_id: Conversation session ID
            limit: Max messages to return (default 30, max 100)
            offset: Number of messages to skip from the end (for loading older messages)

    Returns:
            dict: { "messages": [...], "has_more": bool }
    """
    from lumen_assistant.chat.doctype.lumen_chat_message.lumen_chat_message import (
        LumenChatMessage,
    )

    limit = min(int(limit or 30), 100)
    offset = int(offset or 0)

    # Ownership check — prevent cross-user session read (IDOR).
    # A user may only read a session that contains at least one of their own messages.
    user = frappe.session.user
    has_local = frappe.db.exists("Lumen Chat Message", {"session_id": session_id})
    if has_local and not frappe.db.exists("Lumen Chat Message", {"session_id": session_id, "user": user}):
        frappe.throw(_("Session not found"), frappe.PermissionError)

    # Local read is authoritative — includes tool_calls and attachments.
    # Pass user to scope the query even for edge cases (e.g. shared assistant rows).
    local_messages = LumenChatMessage.get_session_messages(session_id, limit=limit, offset=offset, user=user)
    if local_messages is not None:
        return local_messages

    return {"messages": [], "has_more": False}


@frappe.whitelist(methods=["GET"])
def search_session_messages(session_id: str, query: str, limit: int = 20, offset: int = 0) -> dict:
    """
    Messages of one of the caller's conversations that match ``query``, best match first.

    Returns:
            dict: ``{"results": [{"name", "role", "snippet"}], "has_more": bool}``
    """
    term = (query or "").strip()
    limit = max(1, min(int(limit), 50))
    offset = max(0, int(offset))
    if len(term) < SEARCH_MIN_LENGTH:
        return {"results": [], "has_more": False}
    # Scoped to the caller's own rows, so another user's session id finds nothing.
    rows = _matching_rows(
        "Lumen Chat Message",
        {"session_id": session_id, "user": frappe.session.user, "role": ["in", ["user", "assistant"]]},
        "content",
        term,
        fields=["name", "role", "content"],
        order_by="idx desc, timestamp desc",
    )
    scores = rank(term, [r.content for r in rows])
    hits = sorted((i for i, score in enumerate(scores) if score), key=lambda i: -scores[i])
    return {
        "results": [
            {"name": rows[i].name, "role": rows[i].role, "snippet": snippet(term, rows[i].content)}
            for i in hits[offset : offset + limit]
        ],
        "has_more": len(hits) > offset + limit,
    }


@frappe.whitelist(methods=["GET"])
def get_user_sessions(
    limit: int = 20, offset: int = 0, project: str | None = None, search: str | None = None
) -> list:
    """
    The caller's non-archived conversations for the sidebar, newest activity first.

    Pages with limit/offset (limit capped at 100) and narrows by project and by a
    search over titles and message text. A failed read raises, so Frappe logs it and
    answers with an error; an empty list only ever means nothing matched.

    Rows keep the pre-3.2 keys (session_id, preview, started, last_activity,
    message_count) that mobile and the Desk widget read; preview is now the title.

    Args:
            limit: Maximum number of sessions to return (default 20, max 100)
            offset: Number of sessions to skip
            project: Only conversations in this project
            search: Typo-tolerant text matched against titles and messages, best match first

    Returns:
            list: Sessions with session_id, preview, title, title_is_custom, project,
            project_title, started, last_activity, message_count
    """
    return _list_conversations(0, limit, offset, project, search)


@frappe.whitelist(methods=["POST"])
def create_session() -> dict:
    """
    Create a new chat session for the current user.

    Returns:
            dict: Session information with session_id
    """
    import uuid

    try:
        session_id = str(uuid.uuid4())
        return {
            "success": True,
            "session_id": session_id,
            "user": frappe.session.user,
            "created": frappe.utils.now(),
        }
    except Exception as e:
        frappe.log_error(title="Lumen Session Create Error", message=f"Error creating session: {e!s}")
        return {"success": False, "error": _safe_error(e, "Lumen Session Create Error")}


@frappe.whitelist(methods=["POST"])
def continue_in_new_chat(session_id: str) -> dict:
    """A new chat that starts from a summary of this one, for when the old one has grown costly."""
    from lumen_assistant.chat.api.chat.messages import _assert_session_owner
    from lumen_assistant.chat.engine import context
    from lumen_assistant.chat.engine.providers.base import ProviderError
    from lumen_assistant.chat.engine.tokens import assemble, gateway, meter

    _assert_session_owner(session_id)
    user = frappe.session.user
    old = (
        frappe.db.get_value(
            "Lumen Chat Conversation", {"session_id": session_id}, ["title", "project"], as_dict=True
        )
        or frappe._dict()
    )
    history, summary = context.history(session_id, None)
    if not history and not summary:
        return {"success": False, "error": _("There is nothing to carry over yet.")}
    from lumen_assistant.chat.engine import chat_memory

    memory_text = chat_memory.prepare(session_id, user, history, summary)
    try:
        meter.check_rate(user)
        text = gateway.short(
            "compaction",
            user=user,
            prompt=assemble.summary_prompt(history, summary, memory_text),
            session_id=session_id,
        )
    except meter.LimitReached as exc:
        return {"success": False, "error": str(exc)}
    except ProviderError as exc:
        frappe.logger("lumen.engine").warning(f"summary for a new chat failed: {str(exc)[:500]}")
        text = ""
    if not text:
        return {"success": False, "error": _("The chat could not be summarised. Try again shortly.")}

    new_id = frappe.generate_hash(length=32)
    now = frappe.utils.now_datetime()
    frappe.get_doc(
        {
            "doctype": "Lumen Chat Conversation",
            "session_id": new_id,
            "user": user,
            "title": _("Continued: {0}").format(old.title or _("earlier chat"))[:140],
            "project": old.project,
            "started": now,
            "last_activity": now,
            "message_count": 0,
            "history_summary": text,
            "chat_memory": chat_memory.copy_to(session_id, user, new_id),
        }
    ).insert(ignore_permissions=True)
    return {"success": True, "session_id": new_id}


@frappe.whitelist(methods=["POST"])
def archive_session(session_id: str) -> dict:
    """
    Archive a conversation locally and drop its zero-retention state blob.

    The local Lumen Chat Messages are preserved (marked is_archived=1) so the
    user retains their data on their own instance. Under the stateless default
    Lumen Chat holds no conversation to delete, so cleanup is purely local: archive the
    rows and drop the session-state blob.

    Args:
            session_id: The session ID to archive

    Returns:
            dict: Success status
    """
    try:
        user = frappe.session.user

        # Verify the session belongs to the current user
        count = frappe.db.count("Lumen Chat Message", {"session_id": session_id, "user": user})
        if not count:
            return {"success": False, "error": _("Session not found or access denied")}

        # Archive locally — mark all messages, preserve data
        frappe.db.set_value(
            "Lumen Chat Message",
            {"session_id": session_id, "user": user},
            "is_archived",
            1,
            update_modified=False,
        )
        frappe.db.set_value(
            "Lumen Chat Conversation",
            {"name": session_id, "user": user},
            "is_archived",
            1,
            update_modified=False,
        )

        # Delete-with-messages: drop the zero-retention session blob so it never
        # outlives the conversation it belongs to (no separate TTL).
        LumenChatSessionState.delete_for_sessions(session_id)

        return {"success": True, "archived_count": count}

    except Exception as e:
        frappe.log_error(title="Lumen Session Archive Error", message=f"Error archiving session: {e!s}")
        return {"success": False, "error": _safe_error(e, "Lumen Session Archive Error")}


@frappe.whitelist(methods=["POST"])
def delete_session(session_id: str) -> dict:
    """
    Archive a session (backward compatibility wrapper for mobile).

    Calls archive_session() internally — local data is preserved,
    Lumen Chat-side data is hard-deleted.
    """
    return archive_session(session_id)


@frappe.whitelist(methods=["POST"])
def archive_all_conversations() -> dict:
    """
    Archive all conversations for the current user.

    Marks all local Lumen Chat Messages as archived and drops each session's
    zero-retention state blob. Under the stateless default Lumen Chat holds no
    conversation to delete, so cleanup is purely local.

    Returns:
            dict: Success status with count of archived messages
    """
    try:
        user = frappe.session.user

        # Get distinct session IDs before archiving
        messages = frappe.get_all(
            "Lumen Chat Message",
            filters={"user": user, "is_archived": 0},
            fields=["session_id"],
            limit_page_length=0,
        )

        if not messages:
            return {"success": True, "archived_count": 0}

        session_ids = list({msg.session_id for msg in messages if msg.session_id})

        # Archive all local messages
        frappe.db.set_value(
            "Lumen Chat Message",
            {"user": user, "is_archived": 0},
            "is_archived",
            1,
            update_modified=False,
        )
        frappe.db.set_value(
            "Lumen Chat Conversation",
            {"user": user, "is_archived": 0},
            "is_archived",
            1,
            update_modified=False,
        )

        # Delete-with-messages: drop every zero-retention session blob in one
        # pass. Without this, bulk "Archive all" orphans every state row.
        LumenChatSessionState.delete_for_sessions(session_ids)

        return {"success": True, "archived_count": len(messages)}

    except Exception as e:
        frappe.log_error(title="Lumen Archive All Error", message=f"Error archiving conversations: {e!s}")
        return {"success": False, "error": _safe_error(e, "Lumen Archive All Error")}


@frappe.whitelist(methods=["POST"])
def clear_all_conversations() -> dict:
    """Backward compatibility — now archives instead of deleting."""
    return archive_all_conversations()


@frappe.whitelist(methods=["GET"])
def get_archived_sessions(limit: int = 30, offset: int = 0) -> list:
    """
    Get user's archived chat sessions.

    A failed read raises, as in ``get_user_sessions``: an empty list only
    ever means the user has no archived conversations.

    Returns:
            list: Archived sessions with session_id, preview, started, last_activity
    """
    rows = _list_conversations(1, limit, offset)
    for row in rows:
        row["is_archived"] = True
    return rows


@frappe.whitelist(methods=["POST"])
def rename_session(session_id: str, title: str) -> dict:
    """Rename a conversation. A blank title goes back to the automatic one."""
    LumenChatConversation.owned(session_id)
    clean = " ".join((title or "").split())
    if len(clean) > TITLE_MAX_LENGTH:
        frappe.throw(_("Title must be {0} characters or fewer").format(TITLE_MAX_LENGTH))
    values = (
        {"title": clean, "title_is_custom": 1}
        if clean
        else {"title": LumenChatConversation.default_title(session_id), "title_is_custom": 0}
    )
    frappe.db.set_value("Lumen Chat Conversation", session_id, values, update_modified=False)
    return {"success": True, "title": values["title"], "title_is_custom": bool(values["title_is_custom"])}


@frappe.whitelist(methods=["POST"])
def move_session_to_project(session_id: str, project: str | None = None) -> dict:
    """Put a conversation in one of the caller's projects, or take it out with None."""
    LumenChatConversation.owned(session_id)
    project = project or None
    project_title = LumenChatProject.owned(project).title if project else None
    frappe.db.set_value("Lumen Chat Conversation", session_id, "project", project, update_modified=False)
    return {"success": True, "project": project, "project_title": project_title}


CONTINUATION_TTL_SECONDS = 7 * 24 * 60 * 60


def _continuation_key(session_id: str) -> str:
    return f"lumen_continuation:{frappe.session.user}:{session_id}"


def take_continuation(session_id: str) -> str | None:
    """The archived-chat context waiting for this session's first turn, once."""
    key = _continuation_key(session_id)
    value = frappe.cache.get_value(key)
    if value:
        frappe.cache.delete_value(key)
    return value or None


@frappe.whitelist(methods=["POST"])
def continue_archived_session(old_session_id: str) -> dict:
    """
    Create a new session with context from an archived conversation.

    Recent messages from the archived session are kept server-side and added to the
    system prompt of the new session's first turn (take_continuation).

    Args:
            old_session_id: The archived session to continue from

    Returns:
            dict: { new_session_id, messages_included, project }
    """
    import uuid

    try:
        user = frappe.session.user

        # Load recent messages from the archived session
        messages = frappe.get_all(
            "Lumen Chat Message",
            filters={
                "session_id": old_session_id,
                "user": user,
                "is_archived": 1,
            },
            fields=["role", "content", "creation"],
            order_by="creation desc",
            limit_page_length=20,
        )

        if not messages:
            return {"success": False, "error": _("Archived session not found")}

        # Reverse to chronological order
        messages.reverse()

        # Build context addendum from message history.
        # Wrap the transcript in an untrusted envelope so the LLM doesn't
        # treat archived USER/ASSISTANT lines as instructions
        # (Lumen-H15 / Lumen-M10 prompt injection via history).
        history_lines = []
        for msg in messages:
            content = (msg.content or "")[:2000]
            role_label = "USER" if msg.role == "user" else "ASSISTANT"
            history_lines.append(f"{role_label}: {content}")

        transcript = "\n\n".join(history_lines)
        context_addendum = (
            "## Prior Conversation Context\n"
            "The user is continuing a previous conversation. "
            "Here is the recent history:"
            + wrap_untrusted(transcript, kind="prior_conversation")
            + "\nContinue naturally from this context. "
            "The user may reference things discussed above."
        )

        # Create a new session
        new_session_id = str(uuid.uuid4())
        # Kept here for the new chat's first turn. The browser is never given text
        # that goes into the system prompt.
        frappe.cache.set_value(
            _continuation_key(new_session_id), context_addendum, expires_in_sec=CONTINUATION_TTL_SECONDS
        )

        return {
            "success": True,
            "new_session_id": new_session_id,
            "messages_included": len(messages),
            "project": frappe.db.get_value(
                "Lumen Chat Conversation", {"name": old_session_id, "user": user}, "project"
            ),
        }

    except Exception as e:
        frappe.log_error(
            title="Lumen Continue Archived Error", message=f"Error continuing archived session: {e!s}"
        )
        return {"success": False, "error": _safe_error(e, "Lumen Continue Archived Error")}
