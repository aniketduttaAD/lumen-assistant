# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""User profile for AI personalisation, stored as JSON on Lumen Chat User Preferences.profile and
read into the system prompt (engine/context.py)."""

from __future__ import annotations

import json

import frappe
from frappe import _

FIELDS = ("display_name", "job_title", "department", "about", "custom_instructions", "locale", "timezone")
MAX_CHARS = 2000


def load_profile(user: str) -> dict:
    raw = frappe.db.get_value("Lumen Chat User Preferences", user, "profile")
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        data = {}
    return {f: (data.get(f) if isinstance(data, dict) else None) for f in FIELDS}


@frappe.whitelist(methods=["GET"])
def get_profile() -> dict:
    """The current user's profile; every field None until they fill it in."""
    return load_profile(frappe.session.user)


@frappe.whitelist(methods=["POST"])
def update_profile(
    display_name: str | None = None,
    job_title: str | None = None,
    department: str | None = None,
    about: str | None = None,
    custom_instructions: str | None = None,
    locale: str | None = None,
    timezone: str | None = None,
) -> dict:
    """Update the provided (non-None) fields of the current user's profile."""
    given = {
        "display_name": display_name,
        "job_title": job_title,
        "department": department,
        "about": about,
        "custom_instructions": custom_instructions,
        "locale": locale,
        "timezone": timezone,
    }
    changes = {k: (v or "").strip()[:MAX_CHARS] or None for k, v in given.items() if v is not None}
    if not changes:
        frappe.throw(_("No fields to update"), frappe.ValidationError)
    from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
        LumenChatUserPreferences,
    )

    profile = {**load_profile(frappe.session.user), **changes}
    LumenChatUserPreferences.get_or_create_preferences().db_set(
        "profile", json.dumps(profile, ensure_ascii=False)
    )
    return {"success": True, "message": _("Profile updated")}
