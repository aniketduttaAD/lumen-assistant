# Lumen Assistant - Access Gate API
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Pre-auth gate that decides whether the Lumen widget renders and chat is enabled.

Chat is open to every logged-in user while Lumen Chat is enabled. There are no seats: what a user
can read or change is still decided by Frappe permissions inside each tool.
"""

from __future__ import annotations

import frappe
from frappe import _

from lumen_assistant.chat.gate import is_chat_enabled


def has_seat(user: str) -> bool:
    """Every logged-in user may chat; kept for callers that asked about seats."""
    return bool(user) and user != "Guest"


def _is_lumen_member(user: str) -> bool:
    """Every logged-in user may chat; kept for callers that asked about membership."""
    return has_seat(user)


def _discovery_preferences(prefs) -> dict:
    """The user's Settings → Home switch for progress, plus the stored state (None if never saved).

    The switch reads as on until the user turns it off (also before the column exists, mid-migrate).
    """
    from lumen_assistant.chat.home_preferences import parse_discovery_state

    def on(field: str) -> bool:
        value = getattr(prefs, field, None)
        return True if value is None else bool(int(value))

    return {
        "show_progress": on("show_progress"),
        # None until the first save: the page then ticks what the user already did, without toasts.
        "state": parse_discovery_state(raw) if (raw := getattr(prefs, "discovery_state", None)) else None,
    }


def _api_key_configured(settings) -> bool:
    """A key for the provider the chat uses: OpenRouter when chosen, else Gemini."""
    if settings.llm_provider == "OpenRouter":
        return bool(settings.get_password("openrouter_api_key", raise_exception=False))
    return bool(settings.get_password("gemini_api_key", raise_exception=False))


# Called on every page load to decide whether to render the chat widget.
# Must work pre-auth so guests see an onboarding CTA; returns only a
# boolean + a public reason string, never site data or keys.
@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep: guest-whitelisted-method
def can_use_lumen() -> dict:
    """
    Check if the current user can use Lumen.

    Returns:
            dict: {
                    "show_widget": bool,
                    "can_use": bool,
                    "status": str (ready|chat_module_disabled|no_role|error),
                    "is_admin": bool,
                    "reason": str (if can_use is False),
                    "preferences": dict (UI settings),
                    "enable_browser_diagnostics": bool (recorder kill switch;
                            see widget_diagnostics_recorder.js's setEnabled)
            }
    """
    try:
        user = frappe.session.user
        is_admin = "System Manager" in frappe.get_roles(user) or user == "Administrator"
        # With chat off, diagnostics is False regardless of the per-feature flag: there is no
        # assistant to consume the buffers.
        if not is_chat_enabled():
            return {
                "show_widget": False,
                "can_use": False,
                "status": "chat_module_disabled",
                "is_admin": is_admin,
                "user": user,
                "enable_browser_diagnostics": False,
            }

        settings = frappe.get_single("Lumen Chat Settings")
        base_response = {
            "show_widget": True,
            "is_admin": is_admin,
            "user": user,
            "enable_browser_diagnostics": bool(getattr(settings, "enable_browser_diagnostics", True)),
            "api_key_configured": _api_key_configured(settings),
        }
        if user == "Guest":
            return {
                **base_response,
                "show_widget": False,
                "can_use": False,
                "status": "no_role",
                "reason": _("Please log in to use the assistant."),
            }

        from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
            LumenChatUserPreferences,
        )

        prefs = LumenChatUserPreferences.get_or_create_preferences()
        return {
            **base_response,
            "can_use": True,
            "status": "ready",
            "preferences": {
                "keyboard_shortcut": (
                    prefs.keyboard_shortcut
                    if prefs.keyboard_shortcut and prefs.keyboard_shortcut != "Ctrl+K"
                    else "Ctrl+Shift+K"
                )
                if prefs.enable_keyboard_shortcut
                else None,
                "show_suggested_prompts": prefs.show_suggested_prompts,
                "hide_widget": int(getattr(prefs, "hide_widget", 0) or 0),
                "privacy_consent_complete": bool(getattr(prefs, "privacy_consent_complete", 0)),
                "discovery": _discovery_preferences(prefs),
            },
        }

    except Exception as e:
        frappe.log_error(title="Lumen API Error", message=f"Error in can_use_lumen: {e!s}")
        return {
            "show_widget": False,
            "can_use": False,
            "status": "error",
            "is_admin": False,
            "reason": _("Error checking Lumen availability"),
            # No enable_browser_diagnostics key here, deliberately: its ABSENCE tells the client
            # this is an inferred fail-open value, not a real answer to persist.
        }
