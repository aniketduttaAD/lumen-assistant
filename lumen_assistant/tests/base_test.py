# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Shared Frappe test case for Lumen Assistant."""

from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase

CUSTOM_TEST_DOCTYPE = "Lumen Undo Test"


class BaseAssistantTest(FrappeTestCase):
    """Integration test base. Frappe rolls the class transaction back at teardown."""

    def make_throwaway_user(self, prefix: str, roles: tuple[str, ...] = ()) -> str:
        email = f"{prefix}-{frappe.generate_hash(length=8)}@example.com"
        if not frappe.db.exists("User", email):
            user = frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": prefix,
                    "send_welcome_email": 0,
                    "user_type": "System User",
                }
            )
            for role in roles:
                user.append("roles", {"role": role})
            user.insert(ignore_permissions=True)
        return email

    def act_as(self, user: str) -> None:
        frappe.set_user(user)

    def make_desk_user(self, prefix: str) -> str:
        """A System User with Desk access and no System Manager role."""
        return self.make_throwaway_user(prefix, roles=("Desk User",))


def ensure_custom_test_doctype() -> str:
    """Create the custom DocType used by undo tests when the site does not have it."""
    if frappe.db.exists("DocType", CUSTOM_TEST_DOCTYPE):
        return CUSTOM_TEST_DOCTYPE
    doc = frappe.get_doc(
        {
            "doctype": "DocType",
            "name": CUSTOM_TEST_DOCTYPE,
            "module": "Chat",
            "custom": 1,
            "autoname": "hash",
            "fields": [
                {"fieldname": "title", "fieldtype": "Data", "label": "Title"},
                {"fieldname": "notes", "fieldtype": "Small Text", "label": "Notes"},
            ],
            "permissions": [{"role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1}],
        }
    )
    doc.insert(ignore_permissions=True)
    return CUSTOM_TEST_DOCTYPE
