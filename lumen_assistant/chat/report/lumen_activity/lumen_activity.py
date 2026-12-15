# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# AGPL-3.0-or-later — see <https://www.gnu.org/licenses/>.

"""What the assistant changed, when and from which chat.

Everyone sees their own rows. Administrators may pick another user or see all.
"""

import frappe
from frappe import _
from frappe.utils import add_days, today

from lumen_assistant.utils.permissions import check_assistant_admin_permission

# Tools that write records or send messages.
CHANGE_TOOLS = (
    "create_document",
    "update_document",
    "delete_document",
    "document_action",
    "run_workflow",
    "send_email",
    "reply_to_helpdesk_ticket",
    "add_crm_activity",
    "convert_crm_lead",
    "add_custom_field",
    "configure_naming_series",
    "create_dashboard",
    "create_dashboard_chart",
    "attach_chat_file",
    "start_import",
    "run_migration_plan",
    "import_opening_stock",
    "import_opening_invoices",
    "import_opening_balances",
)
ROW_LIMIT = 2000


def execute(filters: dict | None = None):
    filters = frappe._dict(filters or {})
    admin = check_assistant_admin_permission(frappe.session.user)
    user = filters.user if admin else frappe.session.user

    conditions = [
        ["timestamp", ">=", filters.from_date or add_days(today(), -30)],
        ["timestamp", "<", add_days(filters.to_date or today(), 1)],
        ["tool_name", "in", CHANGE_TOOLS],
    ]
    if user:
        conditions.append(["user", "=", user])
    # get_all because users without Audit Log read access see their own rows: `user` is forced above.
    rows = frappe.get_all(
        "Lumen Audit Log",
        filters=conditions,
        fields=["timestamp", "user", "tool_name", "status", "target_doctype", "target_name", "session_id"],
        order_by="timestamp desc",
        limit_page_length=ROW_LIMIT,
    )
    return columns(admin), rows


def columns(admin: bool) -> list[dict]:
    result = [
        {"fieldname": "timestamp", "label": _("When"), "fieldtype": "Datetime", "width": 170},
        {"fieldname": "tool_name", "label": _("Action"), "fieldtype": "Data", "width": 170},
        {"fieldname": "status", "label": _("Result"), "fieldtype": "Data", "width": 100},
        {
            "fieldname": "target_doctype",
            "label": _("DocType"),
            "fieldtype": "Link",
            "options": "DocType",
            "width": 160,
        },
        {
            "fieldname": "target_name",
            "label": _("Record"),
            "fieldtype": "Dynamic Link",
            "options": "target_doctype",
            "width": 180,
        },
        {
            "fieldname": "session_id",
            "label": _("Chat"),
            "fieldtype": "Link",
            "options": "Lumen Chat Conversation",
            "width": 160,
        },
    ]
    if admin:
        result.insert(
            1, {"fieldname": "user", "label": _("User"), "fieldtype": "Link", "options": "User", "width": 180}
        )
    return result
