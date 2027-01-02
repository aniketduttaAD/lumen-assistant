# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0-or-later

"""Rename leftover access roles and the User enable field to Lumen names.

Callers: bench migrate via patches.txt. Reads Role and Custom Field rows.
Writes renamed Role documents and copies the old enable flag onto lumen_enabled.
"""

from __future__ import annotations

import frappe

_OLD_USER_ROLE = "Assistant" + " User"
_OLD_ADMIN_ROLE = "Assistant" + " Admin"
_OLD_ENABLE_FIELD = "assistant" + "_enabled"

ROLE_RENAMES = (
    (_OLD_USER_ROLE, "Lumen User"),
    (_OLD_ADMIN_ROLE, "Lumen Admin"),
)


def execute():
    for old_name, new_name in ROLE_RENAMES:
        if frappe.db.exists("Role", old_name) and not frappe.db.exists("Role", new_name):
            frappe.rename_doc("Role", old_name, new_name, force=True)
        elif frappe.db.exists("Role", old_name) and frappe.db.exists("Role", new_name):
            _move_role_assignments(old_name, new_name)
            frappe.delete_doc("Role", old_name, force=True, ignore_permissions=True)

    old_field = frappe.db.exists("Custom Field", {"dt": "User", "fieldname": _OLD_ENABLE_FIELD})
    new_field = frappe.db.exists("Custom Field", {"dt": "User", "fieldname": "lumen_enabled"})
    if old_field and not new_field:
        frappe.rename_doc("Custom Field", old_field, "User-lumen_enabled", force=True)
        frappe.db.set_value("Custom Field", "User-lumen_enabled", "fieldname", "lumen_enabled")
    elif old_field and new_field:
        if frappe.db.has_column("User", _OLD_ENABLE_FIELD) and frappe.db.has_column("User", "lumen_enabled"):
            user = frappe.qb.DocType("User")
            (
                frappe.qb.update(user)
                .set(user.lumen_enabled, user[_OLD_ENABLE_FIELD])
                .where((user.lumen_enabled.isnull()) | (user.lumen_enabled == 0))
                .run()
            )
        frappe.delete_doc("Custom Field", old_field, force=True, ignore_permissions=True)

    frappe.clear_cache()


def _move_role_assignments(old_name: str, new_name: str) -> None:
    rows = frappe.get_all("Has Role", filters={"role": old_name}, fields=["name", "parent"])
    for row in rows:
        already = frappe.db.exists("Has Role", {"parent": row.parent, "role": new_name})
        if already:
            frappe.delete_doc("Has Role", row.name, force=True, ignore_permissions=True)
        else:
            frappe.db.set_value("Has Role", row.name, "role", new_name)
