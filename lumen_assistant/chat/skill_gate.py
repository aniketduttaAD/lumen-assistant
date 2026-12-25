# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""A write whose governing skill was not loaded is sent back with that skill.

Callers: chat/engine/agent.py tool loop and load_skill. Tracks frappe.local.lumen_loaded_skills.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import frappe

GOVERNS = {
    "client-script": ("Client Script",),
    "print-format": ("Print Format",),
    "letter-head": ("Letter Head",),
    "add-custom-field": ("Custom Field",),
    "property-setter": ("Property Setter",),
    "user-create": ("create_document:User",),
    "user-access": (
        "update_document:User",
        "create_document:User Permission",
        "update_document:User Permission",
    ),
    "lead-create": ("create_document:Lead", "create_document:CRM Lead"),
    "financial-reports": (
        "generate_report:Profit and Loss Statement",
        "generate_report:Balance Sheet",
        "generate_report:Cash Flow",
        "generate_report:Trial Balance",
        "generate_report:General Ledger",
        "generate_report:Gross Profit",
        "generate_report:Accounts Receivable",
        "generate_report:Accounts Payable",
    ),
}


def loaded_skills() -> set[str]:
    current = getattr(frappe.local, "lumen_loaded_skills", None)
    if current is None:
        current = set()
        frappe.local.lumen_loaded_skills = current
    return current


def mark_loaded(skill_id: str) -> None:
    if skill_id:
        loaded_skills().add(skill_id)


def governing_skill(tool_name: str, arguments: dict | None) -> str | None:
    arguments = arguments or {}
    doctype = arguments.get("doctype") if isinstance(arguments.get("doctype"), str) else ""
    report = arguments.get("report_name") if isinstance(arguments.get("report_name"), str) else ""
    keys = []
    if doctype:
        keys.append(doctype)
        keys.append(f"{tool_name}:{doctype}")
    if report:
        keys.append(f"{tool_name}:{report}")
    for skill_id, targets in GOVERNS.items():
        if any(key in targets for key in keys):
            return skill_id
    return None


def missing_skill(tool_name: str, arguments: dict | None) -> str | None:
    skill_id = governing_skill(tool_name, arguments)
    if not skill_id or skill_id in loaded_skills():
        return None
    return skill_id
