# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Undo for records the chat created or updated.

The assistant lists its creates and updates in a ``changes_made`` block. ``undo_change``
deletes a created record, or puts an updated draft's simple fields back. Only a change the
block lists and has not yet undone, on a message of a session the caller owns, and only
with the caller's own delete or write permission.
"""

import frappe
from frappe import _
from frappe.model.delete_doc import check_if_doc_is_dynamically_linked, check_if_doc_is_linked

from lumen_assistant.chat.approval_policy import undo_values

from ._rate_limits import rate_limit, session_user_or_ip
from .block_builder import find_open_change, mark_change_undone
from .chat.messages import _assert_session_owner

SAVEPOINT = "undo_change"


@frappe.whitelist(methods=["POST"])
@rate_limit(session_user_or_ip, limit=30, seconds=60)
def undo_change(session_id: str, message_id: str, doctype: str, name: str) -> dict:
    """Delete a record the chat created and mark it undone.

    Returns ``{"success": True}``, or ``{"success": False, "reason": ...}`` when
    something now links to the record (nothing is deleted).
    """
    _assert_session_owner(session_id)

    row = frappe.db.get_value(
        "Lumen Chat Message",
        {"session_id": session_id, "message_id": message_id, "role": "assistant"},
        ["name", "user", "creation"],
        as_dict=True,
    )
    change = find_open_change(row.name, doctype, name) if row and row.user == frappe.session.user else None
    if not change:
        frappe.throw(_("This change can't be undone"), frappe.PermissionError)

    if change["undo"] == "restore":
        return _restore(row.name, doctype, name, change)

    if not frappe.db.exists(doctype, name):
        mark_change_undone(row.name, doctype, name)
        return {"success": True}

    if not frappe.has_permission(doctype, "delete", doc=name):
        frappe.throw(
            _("You do not have permission to delete {0} {1}").format(doctype, name),
            frappe.PermissionError,
        )

    owner, creation = frappe.db.get_value(doctype, name, ["owner", "creation"])
    turn_start = frappe.db.get_value(
        "Lumen Chat Message",
        {"session_id": session_id, "role": "user", "creation": ["<=", row.creation]},
        "creation",
        order_by="creation desc",
    )
    # No turn row (retention off, or it was pruned): fall back to the conversation's start, and
    # with neither on record there is nothing to prove the chat created the record.
    bound = turn_start or frappe.db.get_value("Lumen Chat Conversation", session_id, "creation")
    if owner != frappe.session.user or not bound or creation < bound:
        return {"success": False, "reason": _("This record has changed since the chat created it")}

    # delete_doc runs on_trash hooks before it checks links, and Frappe's own hook deletes a
    # Contact or Address linked only to this record, so check links first: Undo never cascades.
    if _is_linked(frappe.get_doc(doctype, name)):
        return {"success": False, "reason": _("Something now links to it")}

    # A link made after that check still refuses the delete; undo what on_trash did then.
    frappe.db.savepoint(SAVEPOINT)
    try:
        frappe.delete_doc(doctype, name)
    except frappe.LinkExistsError:
        frappe.db.rollback(save_point=SAVEPOINT)
        return {"success": False, "reason": _("Something now links to it")}

    frappe.db.release_savepoint(SAVEPOINT)
    mark_change_undone(row.name, doctype, name)
    return {"success": True}


def _restore(message: str, doctype: str, name: str, change: dict) -> dict:
    """Put an updated draft's fields back, only while they still hold what the chat wrote."""
    if not frappe.db.exists(doctype, name):
        return {"success": False, "reason": _("The record no longer exists")}
    doc = frappe.get_doc(doctype, name)
    doc.check_permission("write")
    if (
        doc.docstatus != 0
        or undo_values({"doctype": doctype, "name": name, "data": change["after"]}) != (change["after"])
    ):
        return {"success": False, "reason": _("This record has changed since the chat updated it")}

    frappe.db.savepoint(SAVEPOINT)
    try:
        for field, value in change["before"].items():
            doc.set(field, value if value != "" else None)
        doc.save()
    except frappe.ValidationError as exc:
        frappe.db.rollback(save_point=SAVEPOINT)
        frappe.clear_last_message()
        return {"success": False, "reason": str(exc)[:200]}

    frappe.db.release_savepoint(SAVEPOINT)
    mark_change_undone(message, doctype, name)
    return {"success": True}


def _is_linked(doc) -> bool:
    try:
        check_if_doc_is_linked(doc)
        check_if_doc_is_dynamically_linked(doc)
    except frappe.LinkExistsError:
        # The refusal is returned as a reason, not shown again as Frappe's own message.
        frappe.clear_last_message()
        return True
    return False
