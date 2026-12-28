# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Lumen Chat — after_install hook.

Seeds Lumen Chat Settings defaults on a fresh install so the Form UI reflects
the correct values immediately without requiring the admin to save once.
Mirrors the ERPNext single-DocType install pattern (schema default + explicit
set_single_value so the row exists in the DB immediately).
"""

import frappe

from lumen_assistant.chat.server_setup import DEFAULT_EXPECTED_CHATTERS

# A Single field never reads its schema default once the Singles row exists (AGENTS.md), so each
# of these is written on install where it is absent.
CHAT_DEFAULTS = {
    "expected_concurrent_chatters": DEFAULT_EXPECTED_CHATTERS,
    "relay_in_background_job": 0,
    "default_model": "gemini-4-hydrogen",
    "enable_web_search": 1,
    "user_daily_token_limit": 2_000_000,
    "site_daily_token_limit": 20_000_000,
    "turn_cost_limit_work": 0.5,
    "turn_cost_limit_deep": 2,
    "chat_cost_warning": 3,
    "max_tool_steps": 12,
    "carbon_model_roles": "System Manager",
    "enable_suggested_replies": 0,
    "classic_token_mode": 0,
    "lean_core_tools": 1,
    "tool_result_token_limit": 1500,
    "skills_index_max_chars": 6000,
    "accent_color": "#4F46E5",
}


def after_install() -> None:
    """Seed Lumen Chat Settings defaults and switch Lumen Chat on, on a fresh install."""
    try:
        seed_missing("Lumen Chat Settings", CHAT_DEFAULTS)
        frappe.db.set_single_value("Lumen Settings", "enable_lumen_chat", 1)
        record_index_support()
    except Exception:
        # Lumen Chat Settings table may not exist yet during a partial migration.
        pass


def record_index_support() -> None:
    """Seed the index status; the first build (after_migrate) overwrites it."""
    frappe.db.set_single_value(
        "Lumen Chat Settings",
        "knowledge_index_status",
        "Not built yet. It is stored in the database and builds after the next migrate.",
    )


def seed_missing(doctype: str, values: dict) -> None:
    """Write each value whose field has no row in Singles yet; never overwrite an admin's choice."""
    singles = frappe.qb.DocType("Singles")
    present = set(
        frappe.qb.from_(singles)
        .select(singles.field)
        .where((singles.doctype == doctype) & singles.field.isin(list(values)))
        .run(pluck=True)
    )
    for field, value in values.items():
        if field not in present:
            frappe.db.set_single_value(doctype, field, value)
