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

import frappe


def is_chat_enabled() -> bool:
    """Return True when the Lumen Chat module is enabled.

    Reads `Lumen Settings.enable_lumen_chat`. Cached for the
    duration of the request via `frappe.local`.

    Fail-safe: if the field/doctype isn't available yet — e.g. mid-migration,
    when upgrading from a Lumen build that predates `enable_lumen_chat` — treat
    chat as OFF rather than raising. The transient result is NOT cached, so the
    real value is read once the schema is in place. This gate is a hot-path
    predicate (runs on every doc save via the wildcard dispatcher) and must
    never block a save or a migration.
    """
    cached = getattr(frappe.local, "_lumen_chat_enabled", None)
    if cached is not None:
        return cached

    # Called by assert_chat_access, www/copilot.py, widget embed. Reads site_config lumen_enabled. User instruction: Implement the plan as specified.
    from lumen_assistant.chat.host_gate import host_switched_off

    if host_switched_off():
        frappe.local._lumen_chat_enabled = False
        return False

    try:
        value = frappe.db.get_single_value("Lumen Settings", "enable_lumen_chat")
    except Exception:
        # Field or DocType not present yet (migration in progress / older
        # schema). Off for now; don't cache so we re-read after migrate.
        return False

    enabled = bool(value)
    frappe.local._lumen_chat_enabled = enabled
    return enabled


def clear_chat_gate_cache() -> None:
    """Drop the per-request cache. Call after toggling the gate."""
    if hasattr(frappe.local, "_lumen_chat_enabled"):
        delattr(frappe.local, "_lumen_chat_enabled")


def assert_chat_access() -> None:
    """Refuse the action if Lumen Chat is off or the caller is not logged in."""
    from frappe import _

    if not is_chat_enabled():
        frappe.throw(_("Lumen Chat is disabled."), frappe.PermissionError)
    if frappe.session.user == "Guest":
        frappe.throw(_("Please log in."), frappe.PermissionError)
