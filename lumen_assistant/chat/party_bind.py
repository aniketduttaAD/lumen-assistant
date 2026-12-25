# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Bind portal-customer writes and reads to the caller's linked Customers.

Callers: plugins/core/tools create_document, update_document, list_documents, get_document, search_documents.
No existing module binds party fields. Reads caller_profile; mutates tool argument dicts.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

from typing import Any

import frappe
from frappe import _

from lumen_assistant.chat.caller_profile import resolve

PARTY_DOCTYPES = frozenset(
    {
        "Sales Order",
        "Quotation",
        "Sales Invoice",
        "Delivery Note",
        "Payment Entry",
    }
)
PARTY_FIELD = {
    "Sales Order": "customer",
    "Sales Invoice": "customer",
    "Delivery Note": "customer",
    "Quotation": "party_name",
    "Payment Entry": "party",
}
PARTY_FIELDS = ("customer", "party_name", "customer_name", "party")
CUSTOMER_LIST_DOCTYPES = PARTY_DOCTYPES | frozenset({"Customer", "Address"})


def apply_write(doctype: str | None, data: dict | None) -> dict | None:
    """Force or refuse party fields. Returns an error dict, or None when the write may proceed."""
    profile = resolve()
    if profile["mode"] != "customer":
        return None
    customers = profile["customers"]
    if not doctype:
        return None
    if doctype == "Customer":
        if not customers:
            return _refuse(_("This account is not linked to a Customer."))
        if isinstance(data, dict):
            name = data.get("name") or data.get("customer_name")
            if name and name not in customers:
                return _refuse(_("You can only work with your own Customer."))
        return None
    if doctype not in PARTY_DOCTYPES:
        return None
    if not customers:
        return _refuse(_("This account is not linked to a Customer, so a party document cannot be created."))
    if not isinstance(data, dict):
        return _refuse(_("Party document data is missing."))
    chosen = _party_value(data)
    if len(customers) == 1:
        bound = customers[0]
        if chosen and chosen != bound:
            return _refuse(_("This order belongs to {0}.").format(bound))
        _set_party(data, bound, doctype)
        return None
    if not chosen:
        return _refuse(_("Choose one of your Customers: {0}.").format(", ".join(customers)))
    if chosen not in customers:
        return _refuse(_("You can only create documents for your linked Customers."))
    _set_party(data, chosen, doctype)
    return None


def apply_write_arguments(arguments: dict) -> dict | None:
    """Apply party binding to create/update arguments, including batches."""
    if not isinstance(arguments, dict):
        return None
    documents = arguments.get("documents")
    if isinstance(documents, list):
        for entry in documents:
            if not isinstance(entry, dict):
                continue
            data = entry.get("data")
            if not isinstance(data, dict):
                data = {}
                entry["data"] = data
            error = apply_write(entry.get("doctype") or arguments.get("doctype"), data)
            if error:
                return error
        return None
    records = arguments.get("records")
    if isinstance(records, list):
        for entry in records:
            if isinstance(entry, dict):
                error = apply_write(arguments.get("doctype"), entry)
                if error:
                    return error
        return None
    data = arguments.get("data")
    if not isinstance(data, dict):
        data = {}
        arguments["data"] = data
    return apply_write(arguments.get("doctype"), data)


def scope_list(doctype: str | None, filters: Any) -> tuple[Any, dict | None]:
    """Narrow list filters for a portal customer. Returns (filters, error)."""
    profile = resolve()
    if profile["mode"] != "customer" or not doctype:
        return filters, None
    customers = profile["customers"]
    if doctype not in CUSTOMER_LIST_DOCTYPES:
        return filters, None
    if not customers:
        return filters, _refuse(_("This account is not linked to a Customer."))
    field = PARTY_FIELD.get(doctype, "customer")
    if doctype == "Address":
        names = _customer_addresses(customers)
        if isinstance(filters, list):
            return [*filters, ["name", "in", names or [""]]], None
        filters = dict(filters or {})
        filters["name"] = ["in", names or [""]]
        return filters, None
    if isinstance(filters, list):
        current = None
        for condition in filters:
            if isinstance(condition, (list, tuple)) and condition and condition[0] in (field, "customer"):
                current = condition[-1]
        if isinstance(current, str) and current not in customers:
            return filters, _refuse(_("You can only see your own records."))
        if current:
            return filters, None
        bound = customers[0] if len(customers) == 1 else customers
        return [*filters, [field, "=" if isinstance(bound, str) else "in", bound]], None
    filters = dict(filters or {})
    if doctype == "Customer":
        filters["name"] = ["in", customers]
        return filters, None
    current = filters.get(field) or filters.get("customer")
    if isinstance(current, str) and current not in customers:
        return filters, _refuse(_("You can only see your own records."))
    if not current:
        filters[field] = customers[0] if len(customers) == 1 else ["in", customers]
    return filters, None


def assert_readable(doctype: str | None, name: str | None, data: dict | None = None) -> dict | None:
    """Refuse a portal customer reading another party's record."""
    profile = resolve()
    if profile["mode"] != "customer" or not doctype:
        return None
    customers = profile["customers"]
    if doctype == "Customer":
        if name and name not in customers:
            return _refuse(_("You can only see your own Customer."))
        return None
    if doctype == "Address":
        if name and name not in _customer_addresses(customers):
            return _refuse(_("You can only see your own records."))
        return None
    if doctype not in PARTY_DOCTYPES:
        return None
    if not customers:
        return _refuse(_("This account is not linked to a Customer."))
    record = data
    field = PARTY_FIELD.get(doctype, "customer")
    if record is None and name and frappe.db.exists(doctype, name):
        record = frappe.db.get_value(doctype, name, [field], as_dict=True) or {}
    value = _party_value(record or {})
    if value and value not in customers:
        return _refuse(_("You can only see your own records."))
    return None


def _party_value(data: dict) -> str | None:
    for field in PARTY_FIELDS:
        value = data.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _set_party(data: dict, customer: str, doctype: str | None = None) -> None:
    field = PARTY_FIELD.get(doctype or "", "customer")
    data[field] = customer
    if field != "customer":
        data["customer"] = customer
    if doctype == "Payment Entry":
        data["party"] = customer
        data["party_type"] = "Customer"
    if doctype == "Quotation":
        data["quotation_to"] = data.get("quotation_to") or "Customer"


def _customer_addresses(customers: list[str]) -> list[str]:
    if not customers or not frappe.db.exists("DocType", "Dynamic Link"):
        return []
    return frappe.get_all(
        "Dynamic Link",
        filters={"parenttype": "Address", "link_doctype": "Customer", "link_name": ["in", customers]},
        pluck="parent",
    )


def _refuse(message: str) -> dict:
    return {"success": False, "error": message}
