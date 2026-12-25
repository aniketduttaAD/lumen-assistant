# Lumen Assistant - Widget, Status & Preferences API
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Widget privacy settings, copilot status, user preferences, screen-extract fallback."""

from __future__ import annotations

import json

import frappe
from frappe import _

from lumen_assistant.chat.gate import is_chat_enabled

from .._helpers import (
    _require_system_manager,
    _safe_error,
)


@frappe.whitelist(methods=["GET"])
def get_copilot_status() -> dict:
    """Get Lumen Copilot status for ecosystem integration.

    Lumen-M13: tenant-wide aggregates (``total_conversations``, ``total_users``,
    ``quota_used``, ``plan``) are admin-only signal. Gated to System Manager
    to avoid exposing competitive / social-engineering metadata to every
    authenticated user.
    """
    _require_system_manager()
    try:
        total_conversations = len(
            frappe.get_all("Lumen Chat Message", distinct=True, pluck="session_id", limit_page_length=0)
        )

        total_users = frappe.db.count("Lumen Chat User Preferences")

        from frappe.utils import get_first_day, now

        current_month_start = get_first_day(now())
        monthly_conversations = len(
            frappe.get_all(
                "Lumen Chat Message",
                filters={"creation": [">=", current_month_start]},
                distinct=True,
                pluck="session_id",
                limit_page_length=0,
            )
        )

        from lumen_assistant.chat.engine.tokens.meter import daily_status

        usage = daily_status(frappe.session.user)

        chat_enabled = is_chat_enabled()
        return {
            "status": "active" if chat_enabled else "disabled",
            "enabled": chat_enabled,
            "stats": {
                "total_conversations": total_conversations,
                "monthly_conversations": monthly_conversations,
                "total_users": total_users,
                # Today's tokens for the whole site against its daily limit (0 = no limit).
                "quota_used": usage["site_used"],
                "quota_total": usage["site_limit"],
                "is_unlimited": not usage["site_limit"],
            },
            "version": "2.0.0",
        }

    except Exception as e:
        frappe.log_error(title="Lumen Status Error", message=f"Error getting copilot status: {e!s}")
        return {"status": "error", "error": _safe_error(e, "Lumen Status Error")}


@frappe.whitelist(methods=["GET"])
def get_widget_settings() -> dict:
    """Return the operator's browser-privacy flags for the Desk widget.

    On failure the result is ``{}`` with no ``privacy`` block: the launcher reads a missing
    block as "DOM extraction off", so an error never widens what the widget may read.
    """
    try:
        settings = frappe.get_single("Lumen Chat Settings")

        # Callers: Desk widget launcher. Adds branding name/logo/accent. User instruction: Implement the plan as specified.
        from lumen_assistant.chat.branding import resolve as branding

        return {
            "privacy": {
                "enable_dom_extraction": bool(getattr(settings, "enable_dom_extraction", True)),
                "enable_browser_diagnostics": bool(getattr(settings, "enable_browser_diagnostics", True)),
            },
            "branding": branding(),
        }

    except Exception as e:
        frappe.log_error(title="Lumen Widget Error", message=f"Error getting widget settings: {e!s}")
        return {}


# Explicit allowlist of user-editable fields on Lumen Chat User Preferences.
# Must be kept in sync with lumen_chat_user_preferences.json. Excludes:
#   - system fields (name, owner, creation, modified, docstatus, idx, parent*)
#   - identity field (user — used as autoname)
#   - privacy/consent flags (privacy_consent_complete — mutated via privacy API only)
# Every entry below corresponds to a DocType Field with read_only=0.
ALLOWED_PREFERENCE_FIELDS: frozenset[str] = frozenset(
    {
        "widget_position",
        "widget_theme",
        "enable_keyboard_shortcut",
        "keyboard_shortcut",
        "show_suggested_prompts",
        "hide_widget",
    }
)


@frappe.whitelist(methods=["POST"])
def update_user_preference(field: str, value: str) -> dict:
    """Update a specific field in the user's Lumen preferences.

    Only fields in ``ALLOWED_PREFERENCE_FIELDS`` may be set through this
    endpoint; attempts to mutate system fields (owner, docstatus, flags,
    parent, user) or privacy/consent flags are rejected.
    """
    # Guard against mass-assignment: check the allowlist BEFORE loading the
    # doc so an attacker can't even cause a write attempt. Raise directly so
    # callers (and tests) receive ValidationError — not a success=False dict.
    if field not in ALLOWED_PREFERENCE_FIELDS:
        frappe.throw(_("Field '{0}' is not updatable via this endpoint").format(field))

    try:
        from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
            LumenChatUserPreferences,
        )

        prefs = LumenChatUserPreferences.get_or_create_preferences()

        setattr(prefs, field, value)
        prefs.save(ignore_permissions=True)
        return {"success": True, "message": _("Updated {0}").format(field)}

    except frappe.ValidationError as e:
        return {"success": False, "message": str(e)}
    except Exception as e:
        frappe.log_error(title="Lumen Preference Error", message=f"Error updating user preference: {e!s}")
        return {"success": False, "message": str(e)}
