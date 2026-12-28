# Lumen Assistant - Per-message token usage API
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Token and cost breakdown for one assistant message."""

import frappe
from frappe import _

from lumen_assistant.chat.engine.tokens import meter

from .._helpers import _safe_error


def _can_read_message(message_id: str) -> None:
    row = frappe.db.get_value(
        "Lumen Chat Message",
        {"message_id": message_id, "role": "assistant"},
        ["user", "session_id"],
        as_dict=True,
    )
    if not row:
        frappe.throw(_("Message not found"), frappe.DoesNotExistError)
    if row.user != frappe.session.user and "System Manager" not in frappe.get_roles():
        frappe.throw(_("Not permitted"), frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def get_message_usage(message_id: str):
    """Return token and cost totals for one message, with per-purpose breakdown."""
    try:
        _can_read_message(message_id)
        totals = meter.message_totals(message_id, include_all_purposes=True)
        breakdown = meter.message_usage_breakdown(message_id)
        return {
            "message_id": message_id,
            "tokens_prompt": totals.get("tokens_prompt", 0),
            "tokens_cached": totals.get("tokens_cached", 0),
            "tokens_completion": totals.get("tokens_completion", 0),
            "tokens_thinking": totals.get("tokens_thinking", 0),
            "tokens_tool_prompt": totals.get("tokens_tool_prompt", 0),
            "tokens_total": totals.get("tokens_total", 0),
            "cost": totals.get("cost", 0),
            "is_estimate": bool(totals.get("is_estimate")),
            "calls": totals.get("calls", 0),
            "by_purpose": breakdown,
        }
    except (frappe.DoesNotExistError, frappe.PermissionError):
        raise
    except Exception:
        return _safe_error(_("Could not load message usage."))
