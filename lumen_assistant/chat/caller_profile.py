# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Server-owned caller profile: staff vs portal customer, and linked Customers.

Callers: chat/engine/context.py user_prompt, chat/api/public.py whoami, chat/party_bind.py.
No existing module resolves Website User Customer links. Reads User, Contact, Dynamic Link, Portal User.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import frappe

SALES_ROLES = frozenset(
    {
        "Sales User",
        "Sales Manager",
        "Sales Master Manager",
        "Accounts User",
        "Accounts Manager",
        "System Manager",
        "Administrator",
    }
)


def resolve(user: str | None = None) -> dict:
    """Profile for ``user``. The client must not supply customer as trusted context."""
    user = user or frappe.session.user
    if not user or user == "Guest":
        return {
            "user": user or "Guest",
            "user_type": "Guest",
            "roles": [],
            "customers": [],
            "mode": "guest",
            "display_name": "Guest",
            "can_create_orders": False,
        }

    user_type = frappe.db.get_value("User", user, "user_type") or "System User"
    roles = [role for role in frappe.get_roles(user) if role not in ("All", "Guest")]
    customers = linked_customers(user)
    staff_role = bool(SALES_ROLES.intersection(roles)) or user == "Administrator"
    # Callers: prompt_block and party_bind. Website Users, or Customer-linked users with no Desk sales role, are customer mode. User instruction: Implement the plan as specified.
    mode = "customer" if user_type == "Website User" or (customers and not staff_role) else "staff"

    return {
        "user": user,
        "user_type": user_type,
        "roles": roles,
        "customers": customers,
        "mode": mode,
        "display_name": frappe.utils.get_fullname(user) or user,
        "can_create_orders": _can_create("Sales Order", user),
    }


def linked_customers(user: str) -> list[str]:
    """Customers linked through Contact.user, Dynamic Link, and Customer.portal_users."""
    if not user or user == "Guest":
        return []
    found: list[str] = []

    def add(name: str | None) -> None:
        if name and name not in found and frappe.db.exists("DocType", "Customer") and frappe.db.exists("Customer", name):
            found.append(name)

    if frappe.db.exists("DocType", "Contact"):
        contacts = frappe.get_all("Contact", filters={"user": user}, pluck="name")
        if contacts and frappe.db.exists("DocType", "Dynamic Link"):
            links = frappe.get_all(
                "Dynamic Link",
                filters={
                    "parenttype": "Contact",
                    "parent": ["in", contacts],
                    "link_doctype": "Customer",
                },
                pluck="link_name",
            )
            for name in links:
                add(name)

    if frappe.db.exists("DocType", "Portal User"):
        rows = frappe.get_all(
            "Portal User",
            filters={"user": user, "parenttype": "Customer"},
            pluck="parent",
        )
        for name in rows:
            add(name)

    return found


def prompt_block(user: str | None = None) -> str:
    profile = resolve(user)
    if profile["mode"] != "customer":
        return (
            "Caller mode: staff. Ask which customer when a sales document does not name one. "
            "Do not treat a Customer link on this user as the only customer."
        )
    customers = profile["customers"]
    if not customers:
        return (
            "Caller mode: customer. This portal user is not linked to a Customer. "
            "Do not create party documents. Tell them a Customer must be linked first."
        )
    if len(customers) == 1:
        name = customers[0]
        return (
            f"Caller mode: customer. This user is the Customer {name}. "
            "Never ask which customer. Use that Customer on Sales Order, Quotation, "
            "Sales Invoice, Delivery Note, and similar party documents. "
            "Only discuss records that belong to this Customer."
        )
    listed = ", ".join(customers)
    return (
        f"Caller mode: customer. This user may act only for these Customers: {listed}. "
        "Ask only among these Customers. Do not search the full Customer list."
    )


def _can_create(doctype: str, user: str) -> bool:
    if not frappe.db.exists("DocType", doctype):
        return False
    try:
        return bool(frappe.has_permission(doctype, "create", user=user))
    except Exception:
        return False
