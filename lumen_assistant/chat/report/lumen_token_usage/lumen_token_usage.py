# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Lumen Token Usage: tokens, provider, model, and tool-call breakdown from Lumen Chat Usage Log."""

import frappe
from frappe import _
from frappe.query_builder import Case, Order
from frappe.query_builder.functions import Coalesce, Count, Date, Lower, Max, NullIf, Sum
from frappe.utils import add_days, getdate

GROUPS = {
    "Message": "message_id",
    "User": "user",
    "Provider": "provider",
    "Model": "model",
    "Purpose": "purpose",
    "Day": "day",
}
TOKEN_FIELDS = (
    "tokens_prompt",
    "tokens_cached",
    "tokens_completion",
    "tokens_thinking",
    "tokens_tool_prompt",
    "tokens_total",
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    group = GROUPS.get(filters.get("group_by") or "Message", "message_id")
    return columns(group), data(filters, group)


def _metric_columns(include_tool_metrics: bool) -> list[dict]:
    cols = [
        {"fieldname": "calls", "label": _("LLM Calls"), "fieldtype": "Int", "width": 100},
    ]
    if include_tool_metrics:
        cols.append({"fieldname": "tool_calls", "label": _("Tool Calls"), "fieldtype": "Int", "width": 100})
    cols.extend(
        [
            {"fieldname": "tokens_prompt", "label": _("Input"), "fieldtype": "Int", "width": 110},
            {"fieldname": "tokens_cached", "label": _("Cached Input"), "fieldtype": "Int", "width": 115},
            {"fieldname": "tokens_completion", "label": _("Output"), "fieldtype": "Int", "width": 100},
            {"fieldname": "tokens_thinking", "label": _("Thinking"), "fieldtype": "Int", "width": 100},
            {"fieldname": "tokens_tool_prompt", "label": _("Tool Prompt"), "fieldtype": "Int", "width": 110},
            {"fieldname": "tokens_total", "label": _("Total Tokens"), "fieldtype": "Int", "width": 115},
            {"fieldname": "cost", "label": _("Cost (USD)"), "fieldtype": "Currency", "width": 110},
            {"fieldname": "tokens_per_call", "label": _("Tokens / LLM Call"), "fieldtype": "Int", "width": 135},
        ]
    )
    if include_tool_metrics:
        cols.append(
            {"fieldname": "tokens_per_tool_call", "label": _("Tokens / Tool Call"), "fieldtype": "Int", "width": 140}
        )
    cols.append(
        {"fieldname": "estimated_tokens", "label": _("Of Which Estimated"), "fieldtype": "Int", "width": 135}
    )
    return cols


def columns(group: str) -> list[dict]:
    if group == "message_id":
        lead = [
            {"fieldname": "timestamp", "label": _("Time"), "fieldtype": "Datetime", "width": 155},
            {"fieldname": "user", "label": _("User"), "fieldtype": "Link", "options": "User", "width": 170},
            {"fieldname": "session_id", "label": _("Conversation"), "fieldtype": "Data", "width": 145},
            {"fieldname": "message_id", "label": _("Message ID"), "fieldtype": "Data", "width": 150},
            {"fieldname": "provider", "label": _("Provider"), "fieldtype": "Data", "width": 105},
            {"fieldname": "model", "label": _("Model"), "fieldtype": "Data", "width": 185},
        ]
        return [*lead, *_metric_columns(include_tool_metrics=True)]

    first = {
        "user": {
            "fieldname": "user",
            "label": _("User"),
            "fieldtype": "Link",
            "options": "User",
            "width": 200,
        },
        "provider": {"fieldname": "provider", "label": _("Provider"), "fieldtype": "Data", "width": 130},
        "model": {"fieldname": "model", "label": _("Model"), "fieldtype": "Data", "width": 195},
        "purpose": {"fieldname": "purpose", "label": _("Purpose"), "fieldtype": "Data", "width": 120},
        "day": {"fieldname": "day", "label": _("Day"), "fieldtype": "Date", "width": 110},
    }[group]
    extra = (
        [{"fieldname": "provider", "label": _("Provider"), "fieldtype": "Data", "width": 110}]
        if group == "model"
        else []
    )
    return [first, *extra, *_metric_columns(include_tool_metrics=False)]


def data(filters: frappe._dict, group: str) -> list[dict]:
    log = frappe.qb.DocType("Lumen Chat Usage Log")
    from_date = getdate(filters.get("from_date") or add_days(getdate(), -30))
    to_date = getdate(filters.get("to_date") or getdate())

    effective_model = Coalesce(NullIf(log.served_model, ""), log.model)
    effective_provider = Coalesce(NullIf(log.provider, ""), "gemini")

    if group == "message_id":
        key = Coalesce(NullIf(log.message_id, ""), log.name)
        select_cols = [
            Max(log.timestamp).as_("timestamp"),
            Max(log.user).as_("user"),
            Max(log.session_id).as_("session_id"),
            key.as_("message_id"),
            Max(effective_provider).as_("provider"),
            Max(effective_model).as_("model"),
            Sum(Case().when(log.purpose == "turn", 1).else_(0)).as_("_turn_calls"),
            Sum(Case().when(log.purpose == "compaction", 1).else_(0)).as_("_compaction_calls"),
            Sum(Case().when(log.purpose == "suggestion", 1).else_(0)).as_("_suggestion_calls"),
        ]
        order_col = Max(log.timestamp)
        order_dir = Order.desc
    elif group == "day":
        key = Date(log.timestamp)
        select_cols = [key.as_("day")]
        order_col = key
        order_dir = Order.asc
    elif group == "provider":
        key = effective_provider
        select_cols = [key.as_("provider")]
        order_col = key
        order_dir = Order.asc
    elif group == "model":
        key = effective_model
        select_cols = [key.as_("model"), Max(effective_provider).as_("provider")]
        order_col = key
        order_dir = Order.asc
    else:
        key = log[group]
        select_cols = [key.as_(group)]
        order_col = key
        order_dir = Order.asc

    query = (
        frappe.qb.from_(log)
        .select(
            *select_cols,
            Count(log.name).as_("calls"),
            *(Sum(log[f]).as_(f) for f in TOKEN_FIELDS),
            Coalesce(Sum(log.cost), 0).as_("cost"),
            Sum(Case().when(log.is_estimate == 1, log.tokens_total).else_(0)).as_("estimated_tokens"),
        )
        .where(log.timestamp >= from_date)
        .where(log.timestamp < add_days(to_date, 1))
        .groupby(key)
        .orderby(order_col, order=order_dir)
    )
    if "System Manager" not in frappe.get_roles():
        query = query.where(log.user == frappe.session.user)
    elif filters.get("user"):
        query = query.where(log.user == filters.user)
    if filters.get("provider"):
        query = query.where(Lower(effective_provider) == filters.provider.strip().lower())
    if filters.get("session_id"):
        query = query.where(log.session_id == filters.session_id)

    rows = query.run(as_dict=True)
    for row in rows:
        calls = int(row.get("calls") or 0)
        total = int(row.get("tokens_total") or 0)
        row["tokens_per_call"] = round(total / calls) if calls else 0
        if group == "message_id":
            turn_calls = int(row.pop("_turn_calls", 0) or 0)
            row.pop("_compaction_calls", None)
            row.pop("_suggestion_calls", None)
            tool_calls = max(turn_calls - 1, 0)
            row["tool_calls"] = tool_calls
            row["tokens_per_tool_call"] = round(total / tool_calls) if tool_calls else 0
            row["cost"] = float(row.get("cost") or 0)
    return rows
