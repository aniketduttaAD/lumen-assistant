# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Assistant name, byline, logo, and accent. Host site_config wins.

Callers: www/lumen.py get_boot, chat/api/settings/access.py can_use_lumen.
Reads Lumen Chat Settings branding fields and site_config lumen_assistant_* keys.

"""

from __future__ import annotations

import re

import frappe

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
DEFAULT_LOGO = "/assets/lumen_assistant/images/lumen-animated.svg"


def resolve() -> dict:
    settings = frappe._dict()
    try:
        settings = frappe.get_cached_doc("Lumen Chat Settings")
    except Exception:
        settings = frappe._dict()
    name = _text(frappe.conf.get("lumen_assistant_name") or getattr(settings, "assistant_name", None) or "Lumen")
    byline = _text(frappe.conf.get("lumen_assistant_byline") or getattr(settings, "assistant_byline", None) or "")
    logo = _logo(
        frappe.conf.get("lumen_assistant_logo_url") or getattr(settings, "assistant_logo", None) or DEFAULT_LOGO
    )
    accent = _accent(
        frappe.conf.get("lumen_assistant_accent") or getattr(settings, "accent_color", None) or "#4F46E5"
    )
    return {
        "name": name,
        "byline": byline,
        "logo": logo,
        "accent": accent,
        "accent_hover": _hover(accent),
        "accent_soft": _soft(accent),
    }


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
    return color if _HEX.match(color) else "#4F46E5"


def _hover(color: str) -> str:
    raw = color.lstrip("#")
    rgb = [max(0, int(raw[i : i + 2], 16) - 18) for i in (0, 2, 4)]
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _soft(color: str) -> str:
    raw = color.lstrip("#")
    rgb = [int(raw[i : i + 2], 16) for i in (0, 2, 4)]
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.10)"
