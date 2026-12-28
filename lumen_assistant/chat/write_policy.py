# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Site write ceiling, MCP write policy, Desk-only doctypes, and the MCP write log.

Callers: approval_mode.turn_approval_mode, approval_policy, mcp/server.py tools/call, chat tools.
Reads Lumen Chat Settings write_approval and external_mcp_writes. Writes Lumen MCP Write Log.
"""

from __future__ import annotations

import frappe
from frappe import _

CHAT_MODES = (
    "Ask every time",
    "Auto-approve creates and updates",
    "Auto-approve all changes",
    "Read only",
)
MCP_MODES = (
    "Read only",
    "Ask",
    "Allow creates and updates",
    "Allow all changes",
)
# Session and plan setup still writes site records. Read only must stop those too.
_IMPORT_SETUP_TOOLS = frozenset(
    {
        "start_import_session",
        "set_column_mapping",
        "set_opening_stock",
        "set_opening_invoices",
        "set_opening_balances",
        "dry_run_import",
        "plan_migration",
    }
)


def mutating_tools() -> frozenset[str]:
    """Tools that change site data, send a message, or run privileged code."""
    from lumen_assistant.utils.tool_category_detector import PRIVILEGED_TOOLS
    from lumen_assistant.utils.tool_category_detector import WRITE_TOOLS as CATEGORY_WRITE_TOOLS

    return frozenset(CATEGORY_WRITE_TOOLS) | frozenset(PRIVILEGED_TOOLS) | _IMPORT_SETUP_TOOLS


WRITE_TOOLS = mutating_tools()
DESTRUCTIVE = frozenset(
    {
        "delete_document",
        "document_action",
        "run_workflow",
        "send_email",
        "send_crm_email",
        "reply_to_helpdesk_ticket",
        "replace_chart_of_accounts",
        "run_python_code",
        "run_database_query",
    }
)
DESK_ONLY_DOCTYPES = frozenset(
    {
        "Client Script",
        "Server Script",
        "Webhook",
        "Scheduled Job Type",
        "Custom HTML Block",
        "Website Theme",
        "Website Script",
        "User",
        "Role",
        "Role Profile",
        "User Permission",
        "DocPerm",
        "Custom DocPerm",
        "Workflow",
        "DocType",
        "Module Def",
        "System Settings",
        "OAuth Client",
        "OAuth Bearer Token",
        "Lumen Settings",
        "Lumen Chat Settings",
        "Lumen MCP Write Log",
        "Lumen Proposed Change",
        "Lumen Change Log",
    }
)
MAX_AUTO_APPROVED = 20


def chat_mode() -> str:
    try:
        value = frappe.db.get_single_value("Lumen Chat Settings", "write_approval")
    except Exception:
        value = None
    return value if value in CHAT_MODES else "Auto-approve creates and updates"


def mcp_mode() -> str:
    try:
        value = frappe.db.get_single_value("Lumen Chat Settings", "external_mcp_writes")
    except Exception:
        value = None
    return value if value in MCP_MODES else "Read only"


def session_auto_approve_allowed() -> bool:
    try:
        value = frappe.db.get_single_value("Lumen Chat Settings", "allow_session_auto_approve")
    except Exception:
        return True
    if value is None:
        return True
    return bool(value)


def chat_read_only() -> bool:
    return chat_mode() == "Read only"


def chat_auto_allowed(user_wants_auto: bool) -> bool:
    mode = chat_mode()
    if mode in ("Read only", "Ask every time"):
        return False
    if mode in ("Auto-approve creates and updates", "Auto-approve all changes"):
        return True
    return user_wants_auto


def hop_allowed(session_id: str) -> bool:
    key = f"lumen_auto_writes:{session_id}"
    count = int(frappe.cache().get_value(key) or 0)
    return count < MAX_AUTO_APPROVED


def note_auto_write(session_id: str) -> None:
    key = f"lumen_auto_writes:{session_id}"
    count = int(frappe.cache().get_value(key) or 0) + 1
    frappe.cache().set_value(key, count, expires_in_sec=4 * 3600)


def target_doctype(arguments: dict | None) -> str:
    if not isinstance(arguments, dict):
        return ""
    if isinstance(arguments.get("doctype"), str):
        return arguments["doctype"]
    documents = arguments.get("documents")
    if isinstance(documents, list) and documents and isinstance(documents[0], dict):
        return str(documents[0].get("doctype") or "")
    return ""


def target_name(arguments: dict | None) -> str:
    if not isinstance(arguments, dict):
        return ""
    if isinstance(arguments.get("name"), str):
        return arguments["name"]
    names = arguments.get("names")
    if isinstance(names, list) and names:
        return f"{len(names)} rows"
    return ""


def caller_kind() -> str:
    request = getattr(frappe.local, "request", None)
    if request is None:
        return "session"
    auth = request.headers.get("Authorization") or ""
    lowered = auth.lower()
    if lowered.startswith("bearer "):
        return "oauth"
    if lowered.startswith("token ") or lowered.startswith("basic "):
        return "api_key"
    return "session"


def mcp_write_decision(tool_name: str, arguments: dict | None) -> tuple[str, str]:
    """Return (allow|ask|deny, reason) for an MCP tool call."""
    if tool_name not in WRITE_TOOLS:
        return "allow", "read"
    doctype = target_doctype(arguments)
    if doctype and doctype in DESK_ONLY_DOCTYPES:
        return "deny", _("MCP clients cannot change {0}. Do that in Desk.").format(doctype)
    mode = mcp_mode()
    if mode == "Read only":
        return "deny", _("Writes from other MCP clients are read only on this site.")
    if caller_kind() == "session":
        return "deny", _("A browser session cannot write through MCP. Use Lumen Chat.")
    if mode == "Ask":
        return "ask", _("This MCP write needs confirmation.")
    if mode == "Allow creates and updates" and tool_name in DESTRUCTIVE:
        return "ask", _("Deletes and outbound actions need confirmation.")
    return "allow", mode


def log_mcp_write(tool_name: str, arguments: dict | None, outcome: str, reason: str) -> None:
    if tool_name not in WRITE_TOOLS:
        return
    if not frappe.db.exists("DocType", "Lumen MCP Write Log"):
        return
    try:
        doc = frappe.get_doc(
            {
                "doctype": "Lumen MCP Write Log",
                "user": frappe.session.user,
                "client": caller_kind(),
                "tool": tool_name,
                "target_doctype": target_doctype(arguments),
                "target_name": target_name(arguments),
                "outcome": outcome,
                "reason": (reason or "")[:500],
            }
        )
        doc.insert(ignore_permissions=True)
    except Exception:
        frappe.logger("lumen_assistant").warning("MCP write log insert failed", exc_info=True)


def chat_write_blocked(tool_name: str) -> str | None:
    if tool_name in WRITE_TOOLS and chat_read_only():
        return _("This site is read only for Lumen Chat writes.")
    return None
