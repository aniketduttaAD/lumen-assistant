# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Admin endpoints for reading and updating Lumen Chat token optimization settings."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint

SETTINGS = "Lumen Chat Settings"


def _require_admin() -> None:
    if "System Manager" not in frappe.get_roles():
        frappe.throw(_("Only System Managers can manage token optimization settings."), frappe.PermissionError)


@frappe.whitelist(methods=["GET", "POST"])
def get_token_optimization_settings() -> dict:
    _require_admin()
    doc = frappe.get_cached_doc(SETTINGS)
    return {
        "lean_core_tools": bool(cint(doc.get("lean_core_tools"))),
        "enable_suggested_replies": bool(cint(doc.get("enable_suggested_replies"))),
        "tool_result_token_limit": cint(doc.get("tool_result_token_limit")) or 1500,
        "skills_index_max_chars": cint(doc.get("skills_index_max_chars")) or 1500,
        "max_tool_steps": cint(doc.get("max_tool_steps")) or 6,
        "classic_token_mode": bool(cint(doc.get("classic_token_mode"))),
    }


@frappe.whitelist(methods=["POST"])
def save_token_optimization_settings(
    lean_core_tools: int | bool | None = None,
    enable_suggested_replies: int | bool | None = None,
    tool_result_token_limit: int | None = None,
    skills_index_max_chars: int | None = None,
    max_tool_steps: int | None = None,
    classic_token_mode: int | bool | None = None,
) -> dict:
    _require_admin()
    doc = frappe.get_doc(SETTINGS)
    if lean_core_tools is not None:
        doc.lean_core_tools = 1 if cint(lean_core_tools) else 0
    if enable_suggested_replies is not None:
        doc.enable_suggested_replies = 1 if cint(enable_suggested_replies) else 0
    if tool_result_token_limit is not None:
        doc.tool_result_token_limit = max(500, min(16_000, cint(tool_result_token_limit)))
    if skills_index_max_chars is not None:
        doc.skills_index_max_chars = max(1_000, min(12_000, cint(skills_index_max_chars)))
    if max_tool_steps is not None:
        doc.max_tool_steps = max(2, min(20, cint(max_tool_steps)))
    if classic_token_mode is not None:
        doc.classic_token_mode = 1 if cint(classic_token_mode) else 0
    doc.save()
    return get_token_optimization_settings()
