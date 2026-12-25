# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Assistant name, byline, logo, and accent. Host site_config wins.

Callers: www/copilot.py get_boot, chat/api/settings/access.py can_use_lumen.
Reads Lumen Chat Settings branding fields and site_config lumen_assistant_* keys.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import re

import frappe

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def resolve() -> dict:
    settings = frappe._dict()
    try:
        settings = frappe.get_cached_doc("Lumen Chat Settings")
    except Exception:
        settings = frappe._dict()
    name = _text(frappe.conf.get("lumen_assistant_name") or getattr(settings, "assistant_name", None) or "Lumen")
    byline = _text(frappe.conf.get("lumen_assistant_byline") or getattr(settings, "assistant_byline", None) or "")
    logo = _logo(frappe.conf.get("lumen_assistant_logo_url") or getattr(settings, "assistant_logo", None) or "")
    accent = _accent(frappe.conf.get("lumen_assistant_accent") or getattr(settings, "accent_color", None) or "")
    return {"name": name, "byline": byline, "logo": logo, "accent": accent}


def _text(value) -> str:
    return str(value or "").strip()[:60]


def _logo(value) -> str:
    url = str(value or "").strip()
    if not url:
        return ""
    if url.startswith("/") and not url.startswith("//"):
        return url[:300]
    if url.startswith("https://") or url.startswith("http://"):
        return url[:300]
    return ""


def _accent(value) -> str:
    color = str(value or "").strip()
    return color if _HEX.match(color) else ""
