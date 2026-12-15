# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Notifications for the Lumen Chat SPA: the user's unread Frappe Notification Log rows about Lumen
records (token-limit alerts, workflow trigger results). Dismissing one marks it read."""

import frappe
from frappe import _
from frappe.utils import strip_html

from lumen_assistant.chat.gate import is_chat_enabled

LIMIT = 20


@frappe.whitelist(methods=["GET"])
def get_notifications() -> dict:
    """Unread Lumen notifications for the current user, newest first."""
    user = frappe.session.user
    if not is_chat_enabled():
        return {"notifications": [], "user": ""}
    rows = frappe.get_list(
        "Notification Log",
        filters={"for_user": user, "read": 0, "document_type": ["like", "Lumen %"]},
        fields=["name", "subject", "email_content", "type", "document_type", "document_name", "creation"],
        order_by="creation desc",
        limit=LIMIT,
    )
    return {"notifications": [_shape(row) for row in rows], "user": user}


def _shape(row) -> dict:
    url = None
    if row.document_type and row.document_name:
        url = f"/app/{frappe.scrub(row.document_type).replace('_', '-')}/{row.document_name}"
    return {
        "id": row.name,
        "type": "alert" if row.type == "Alert" else "info",
        "title": strip_html(row.subject or ""),
        "message": strip_html(row.email_content or ""),
        "action_url": url,
        "action_label": _("Open") if url else None,
        "priority": "normal",
        "display_style": "banner",
        "dismissible": True,
        "dismissed": False,
        "created_at": str(row.creation),
    }


@frappe.whitelist(methods=["POST"])
def dismiss_notification(notification_id: str | None = None) -> dict:
    """Mark one of the caller's notifications read."""
    if not notification_id:
        frappe.throw(_("notification_id is required"))
    owner = frappe.db.get_value("Notification Log", notification_id, "for_user")
    if owner != frappe.session.user:
        frappe.throw(_("Notification not found"), frappe.DoesNotExistError)
    frappe.db.set_value("Notification Log", notification_id, "read", 1)
    return {"status": "dismissed", "notification_id": notification_id}
