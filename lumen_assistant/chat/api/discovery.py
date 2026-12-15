# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Lumen Admin's chat card: the on/off switch and the usage summary."""

import frappe
from frappe import _

from lumen_assistant.chat.gate import clear_chat_gate_cache, is_chat_enabled


def _has_chat_admin_perm() -> bool:
    """Return True when the current user can manage Lumen Chat settings."""
    return bool(frappe.has_permission("Lumen Settings", "write"))


@frappe.whitelist(methods=["GET"])
def get_chat_status() -> dict:
    """Return current Lumen Chat enablement state for the Lumen Admin card."""
    if not _has_chat_admin_perm():
        frappe.throw(_("You do not have permission to manage Lumen Chat."), frappe.PermissionError)
    return {
        "enabled": is_chat_enabled(),
        "can_toggle": True,
    }


@frappe.whitelist(methods=["GET"])
def get_chat_analytics() -> dict:
    """Return chat-usage analytics for the Lumen Admin right-column card.

    Single round-trip replacement for the old Lumen workspace number cards
    (Monthly Conversations, Total Messages, Active Users, Credit Usage)
    plus a 30-day daily-message series for the sparkline. Returns
    ``{"enabled": False}`` when chat is off so the caller can hide the
    card entirely without a second call.
    """
    if not _has_chat_admin_perm():
        frappe.throw(_("You do not have permission to manage Lumen Chat."), frappe.PermissionError)

    if not is_chat_enabled():
        return {"enabled": False}

    from datetime import timedelta

    from frappe.query_builder.functions import Count, Date
    from frappe.utils import get_first_day, now, today

    Message = frappe.qb.DocType("Lumen Chat Message")

    month_start = get_first_day(now())
    monthly_row = (
        frappe.qb.from_(Message)
        .select(Count(Message.name).as_("count"))
        .where(Message.creation >= month_start)
        .run(as_dict=True)
    )
    monthly_messages = (monthly_row[0].get("count") if monthly_row else 0) or 0

    total_row = frappe.qb.from_(Message).select(Count(Message.name).as_("count")).run(as_dict=True)
    total_messages = (total_row[0].get("count") if total_row else 0) or 0

    active_row = (
        frappe.qb.from_(Message)
        .select(Count(Message.owner).distinct().as_("count"))
        .where(Message.creation >= month_start)
        .run(as_dict=True)
    )
    active_users = (active_row[0].get("count") if active_row else 0) or 0

    # Today's tokens against the site's daily limit (0 = no limit).
    from lumen_assistant.chat.engine.tokens.meter import daily_status

    status = daily_status(frappe.session.user)
    quota_used = status["site_used"]
    quota_limit = status["site_limit"]

    # 30-day daily series for the sparkline
    today_date = frappe.utils.getdate(today())
    series_start = today_date - timedelta(days=29)
    series_rows = (
        frappe.qb.from_(Message)
        .select(
            Date(Message.creation).as_("day"),
            Count(Message.name).as_("count"),
        )
        .where(Message.creation >= series_start)
        .groupby(Date(Message.creation))
        .run(as_dict=True)
    )
    series_map = {str(r["day"]): int(r["count"] or 0) for r in series_rows}
    series = [
        {
            "day": str(series_start + timedelta(days=i)),
            "count": series_map.get(str(series_start + timedelta(days=i)), 0),
        }
        for i in range(30)
    ]

    return {
        "enabled": True,
        "monthly_messages": monthly_messages,
        "total_messages": total_messages,
        "active_users": active_users,
        "quota_used": quota_used,
        "quota_limit": quota_limit,
        "series": series,
    }


@frappe.whitelist(methods=["POST"])
def toggle_chat(enabled: int | bool) -> dict:
    """Toggle the Lumen Chat module on or off.

    Updates ``Lumen Settings.enable_lumen_chat`` and clears the
    per-request gate cache so the next page load on this Desk session
    reflects the change. All other workers pick up the new state on
    their next request via the per-request cache lookup — no restart
    needed since the chat hooks are registered unconditionally and each
    consumer checks the gate at runtime.

    The Lumen Tools plugin is kept in lockstep with the chat toggle —
    enabling chat auto-enables the plugin (chat is unusable without
    its tools: email, document generation, rich blocks, browser
    bridge); disabling chat auto-disables it. Plugin failures are
    swallowed so they cannot block the chat toggle itself.
    """
    if not _has_chat_admin_perm():
        frappe.throw(_("You do not have permission to manage Lumen Chat."), frappe.PermissionError)

    new_state = 1 if int(enabled) else 0
    settings = frappe.get_single("Lumen Settings")
    settings.enable_lumen_chat = new_state
    settings.save(ignore_permissions=True)

    clear_chat_gate_cache()
    # Drop the Single DocType value cache so subsequent reads on this worker
    # pick up the new value within the same request.
    frappe.clear_document_cache("Lumen Settings", "Lumen Settings")

    lumen_plugin_state = _sync_lumen_plugin_state(bool(new_state))

    return {
        "enabled": bool(new_state),
        "lumen_plugin": lumen_plugin_state,
    }


def _sync_lumen_plugin_state(should_be_enabled: bool) -> str:
    """Keep the Lumen Tools plugin in lockstep with the chat toggle.

    Returns a short status string: ``"enabled"``, ``"disabled"``,
    ``"unchanged"`` (already in the desired state), or ``"error"``
    (plugin operation failed — logged but swallowed so it cannot
    block the chat toggle). Idempotent.
    """
    from lumen_assistant.utils.plugin_manager import get_plugin_manager

    try:
        manager = get_plugin_manager()
        currently_enabled = "lumen" in manager.get_enabled_plugins()
        if should_be_enabled and not currently_enabled:
            manager.enable_plugin("lumen")
            return "enabled"
        if not should_be_enabled and currently_enabled:
            manager.disable_plugin("lumen")
            return "disabled"
        return "unchanged"
    except Exception:
        frappe.log_error(
            title="Lumen Chat: failed to sync Lumen plugin state",
            message=frappe.get_traceback(),
        )
        return "error"
