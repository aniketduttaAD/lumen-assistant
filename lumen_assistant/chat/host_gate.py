# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Host kill switch. A site_config value the settings form cannot override.

Callers: chat/gate.py is_chat_enabled, api/lumen_endpoint.py handle_mcp.
No existing module reads site_config lumen_enabled. Reads frappe.conf only.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import frappe


def host_switched_off() -> bool:
    """True when site_config sets lumen_enabled to 0, false, or off."""
    value = frappe.conf.get("lumen_enabled")
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"0", "false", "off", "no"}
    return not bool(value)


def mcp_server_enabled() -> bool:
    """Lumen Settings.server_enabled, treating a missing field as on."""
    try:
        value = frappe.db.get_single_value("Lumen Settings", "server_enabled")
    except Exception:
        return True
    if value is None:
        return True
    return bool(int(value)) if str(value).isdigit() else bool(value)
