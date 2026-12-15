# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""
Streaming event history and tool execution statistics.

NOTE: As of 2026-04-11, UI rendering uses snapshot-based blocks persisted on
Lumen Message (the ``blocks`` JSON field). These event endpoints are retained
for audit trail, analytics dashboards, and admin debugging only — they are no
longer called by the SPA, widget, or mobile app for message reconstruction.
"""

import json

import frappe
from frappe import _

from ._helpers import _require_system_manager, _safe_error


@frappe.whitelist(methods=["GET"])
def get_message_events(
    session_id: str,
    message_id: str | None = None,
    event_types: str | list[str] | None = None,
    limit: int = 100,
    offset: int = 0,
):
    """
    Get persisted streaming events for a conversation.

    Returns thinking blocks, tool calls, and their results that were
    captured during the streaming conversation. Retained for audit trail
    and analytics — UI rendering uses the blocks snapshot on Lumen Message.

    Args:
            session_id: Conversation session ID
            message_id: Optional message ID to filter events
            event_types: Optional JSON array of event types to filter
            limit: Number of events to return (default 100)
            offset: Pagination offset (default 0)

    Returns:
            dict: {
                    "events": [...],
                    "pagination": {...}
            }
    """
    try:
        # Ownership check — verify the caller owns at least one message in the
        # requested session before reading it. Prevents
        # cross-user event enumeration via a guessed session_id.
        if not frappe.db.exists(
            "Lumen Chat Message",
            {"session_id": session_id, "user": frappe.session.user},
        ):
            frappe.throw(_("Session not found"), frappe.PermissionError)

        if isinstance(event_types, str) and event_types:
            try:
                event_types = json.loads(event_types)
            except json.JSONDecodeError:
                event_types = None

        filters = {"session_id": session_id, "role": "assistant"}
        if message_id:
            filters["message_id"] = message_id
        rows = frappe.get_all(
            "Lumen Chat Message",
            filters=filters,
            fields=["message_id", "blocks", "timestamp"],
            order_by="idx asc",
            limit_page_length=0,
        )
        events = []
        for row in rows:
            for block in _json_list(row.blocks):
                if event_types and block.get("type") not in event_types:
                    continue
                events.append({"message_id": row.message_id, "timestamp": str(row.timestamp), **block})
        limit, offset = int(limit), int(offset)
        return {
            "success": True,
            "events": events[offset : offset + limit],
            "pagination": {"total": len(events), "limit": limit, "offset": offset},
        }
    except frappe.PermissionError:
        # Let Frappe return a proper 403 rather than swallowing as a generic error
        raise
    except Exception as e:
        frappe.log_error(title="Lumen Events Error", message=f"Error getting message events: {e!s}")
        return {"success": False, "error": _safe_error(e, "Lumen Events Error")}


@frappe.whitelist(methods=["GET"])
def get_tool_stats(
    session_id: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
):
    """
    Get aggregated tool execution statistics.

    Admin only - useful for monitoring tool usage patterns.

    Args:
            session_id: Optional - filter stats for specific conversation
            from_date: Optional - filter stats from this date (ISO format)
            to_date: Optional - filter stats until this date (ISO format)

    Returns:
            dict: Aggregated tool statistics
    """
    _require_system_manager()

    try:
        filters = {"role": "assistant", "tool_calls": ["is", "set"]}
        if session_id:
            filters["session_id"] = session_id
        if from_date and to_date:
            filters["creation"] = ["between", [from_date, to_date]]
        elif from_date:
            filters["creation"] = [">=", from_date]
        elif to_date:
            filters["creation"] = ["<=", to_date]
        stats: dict[str, dict] = {}
        for raw in frappe.get_all(
            "Lumen Chat Message", filters=filters, pluck="tool_calls", limit_page_length=0
        ):
            for call in _json_list(raw):
                row = stats.setdefault(call.get("name") or "unknown", {"total": 0, "success": 0, "error": 0})
                row["total"] += 1
                row["success" if call.get("status", "success") == "success" else "error"] += 1
        tools = [
            {"tool_name": name, **row} for name, row in sorted(stats.items(), key=lambda i: -i[1]["total"])
        ]
        return {"success": True, "tools": tools, "total_executions": sum(t["total"] for t in tools)}

    except Exception as e:
        frappe.log_error(title="Lumen Stats Error", message=f"Error getting tool stats: {e!s}")
        return {"success": False, "error": _safe_error(e, "Lumen Stats Error")}


def _json_list(raw) -> list[dict]:
    try:
        value = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return []
    return [item for item in value or [] if isinstance(item, dict)]
