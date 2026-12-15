# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# AGPL-3.0-or-later — see <https://www.gnu.org/licenses/>.

"""Health and usage figures for administrators and monitoring.

``check`` answers "can a chat turn run right now", ``metrics`` answers "how did turns and tools
go lately". Both are read-only and limited to administrators.
"""

import socket

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, flt, now_datetime

from lumen_assistant.utils.permissions import check_assistant_admin_permission

MAX_HOURS = 24 * 90
# Enough for percentiles on a busy site without loading the whole table.
MAX_ROWS = 50_000


def _require_admin() -> None:
    if not check_assistant_admin_permission(frappe.session.user):
        frappe.throw(_("Only an administrator can see this."), frappe.PermissionError)


def _database() -> str:
    frappe.db.sql("SELECT 1")
    return "ok"


def _redis() -> str:
    frappe.cache().ping()
    return "ok"


def _queue() -> str:
    """Chat turns as queued jobs need live workers on the relay queue; without the setting, any worker."""
    from frappe.utils.background_jobs import get_workers

    from lumen_assistant.chat.api.chat import relay_dispatch

    if not relay_dispatch.job_relay_enabled():
        return "ok" if get_workers() else "no workers"
    if not relay_dispatch.relay_queue_configured():
        return "relay queue not configured"
    return "ok" if relay_dispatch.relay_worker_counts(fresh=True).live else "no workers"


def _socketio() -> str:
    port = cint(frappe.conf.get("socketio_port")) or 9000
    host = frappe.conf.get("socketio_host") or "127.0.0.1"
    with socket.create_connection((host, port), timeout=1):
        return "ok"


def _turns_are_queued() -> bool:
    from lumen_assistant.chat.api.chat import relay_dispatch

    return relay_dispatch.job_relay_enabled()


def _provider() -> str:
    """Whether a key is configured. No model is called, so this costs nothing."""
    from lumen_assistant.chat.engine.providers import OPENROUTER

    settings = frappe.get_cached_doc("Lumen Chat Settings")
    field = "openrouter_api_key" if settings.llm_provider == OPENROUTER else "gemini_api_key"
    return "ok" if settings.get_password(field, raise_exception=False) else "no key"


@frappe.whitelist(methods=["GET"])
def check() -> dict:
    """``{"healthy": bool, "checks": {name: "ok" | reason}}``."""
    _require_admin()
    checks = {}
    for name, probe in (
        ("database", _database),
        ("redis", _redis),
        ("queue", _queue),
        ("socketio", _socketio),
        ("provider", _provider),
    ):
        try:
            checks[name] = probe()
        except Exception:
            frappe.logger("lumen_assistant").warning(f"health check {name} failed", exc_info=True)
            checks[name] = "unreachable"
    # Without queued chat turns, a chat still works when no worker is running.
    needed = [n for n in checks if n != "queue" or _turns_are_queued()]
    return {"healthy": all(checks[n] == "ok" for n in needed), "checks": checks}


def _percentile(values: list[float], share: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def _ratio(part: float, whole: float) -> float:
    return round(part / whole, 4) if whole else 0.0


@frappe.whitelist(methods=["GET"])
def metrics(hours: int = 24) -> dict:
    """Model-call, spend and tool figures for the last ``hours``."""
    _require_admin()
    hours = max(1, min(cint(hours), MAX_HOURS))
    since = add_to_date(now_datetime(), hours=-hours)

    calls = frappe.get_all(
        "Lumen Chat Usage Log",
        filters={"timestamp": [">=", since]},
        fields=[
            "user",
            "message_id",
            "purpose",
            "tier",
            "success",
            "finish_reason",
            "fallback",
            "tokens_prompt",
            "tokens_cached",
            "tokens_total",
            "estimated_input",
            "cost",
        ],
        order_by="timestamp desc",
        limit_page_length=MAX_ROWS,
    )
    turns: dict[tuple, float] = {}
    by_tier: dict[str, float] = {}
    for call in calls:
        if call.message_id:
            key = (call.user, call.message_id)
            turns[key] = turns.get(key, 0.0) + flt(call.cost)
        tier = call.tier or "other"
        by_tier[tier] = by_tier.get(tier, 0.0) + flt(call.cost)
    prompt = sum(cint(c.tokens_prompt) for c in calls)
    # Estimate error only over calls the provider actually counted.
    counted = [c for c in calls if c.estimated_input and c.tokens_prompt]

    tools = frappe.get_all(
        "Lumen Audit Log",
        filters={"creation": [">=", since], "tool_name": ["is", "set"]},
        fields=["tool_name", "status", "execution_time"],
        order_by="creation desc",
        limit_page_length=MAX_ROWS,
    )
    by_tool: dict[str, dict] = {}
    for row in tools:
        entry = by_tool.setdefault(row.tool_name, {"calls": 0, "failed": 0, "times": []})
        entry["calls"] += 1
        entry["failed"] += row.status != "Success"
        entry["times"].append(flt(row.execution_time))

    return {
        "hours": hours,
        "truncated": len(calls) == MAX_ROWS or len(tools) == MAX_ROWS,
        "model_calls": len(calls),
        "failed_calls": sum(not c.success for c in calls),
        "fallbacks": sum(bool(c.fallback) for c in calls),
        "length_cut_rate": _ratio(sum(c.finish_reason == "length" for c in calls), len(calls)),
        "cached_input_share": _ratio(sum(cint(c.tokens_cached) for c in calls), prompt),
        "estimate_error": _ratio(
            sum(abs(c.estimated_input - c.tokens_prompt) for c in counted),
            sum(c.tokens_prompt for c in counted),
        ),
        "tokens": sum(cint(c.tokens_total) for c in calls),
        "cost": round(sum(flt(c.cost) for c in calls), 4),
        "turns": len(turns),
        "cost_per_turn_median": round(_percentile(list(turns.values()), 0.5), 6),
        "cost_per_turn_p95": round(_percentile(list(turns.values()), 0.95), 6),
        "cost_by_tier": {tier: round(cost, 4) for tier, cost in by_tier.items()},
        "tools": [
            {
                "tool": name,
                "calls": e["calls"],
                "failed": e["failed"],
                "p95_seconds": round(_percentile(e["times"], 0.95), 3),
            }
            for name, e in sorted(by_tool.items(), key=lambda item: -item[1]["calls"])
        ],
    }


def _app_knowledge_index() -> tuple[bool, str | None]:
    from lumen_assistant.chat.engine.app_knowledge import is_built

    if is_built():
        return True, None
    status = (frappe.db.get_single_value("Lumen Chat Settings", "knowledge_index_status") or "").strip()
    return False, status or _("Index has not run yet (rebuild runs after migrate or from Chat Settings).")


def _token_optimization() -> tuple[bool, str | None]:
    settings = frappe.get_cached_doc("Lumen Chat Settings")
    if cint(settings.get("classic_token_mode")):
        return False, _("Turn off Classic token mode for tier routing and lean tool loading.")
    return True, None


def _oauth_migration_hint() -> tuple[bool, str | None]:
    from lumen_assistant.utils.oauth_compat import get_oauth_settings, is_frappe_v16_or_later

    if is_frappe_v16_or_later():
        return True, None
    oauth = get_oauth_settings()
    hints = []
    if not oauth.get("show_auth_server_metadata"):
        hints.append(_("Enable OAuth authorization-server metadata on Lumen Settings for MCP clients."))
    if not oauth.get("enable_dynamic_client_registration"):
        hints.append(_("Enable dynamic client registration if desktop MCP clients should self-register."))
    if hints:
        return False, " ".join(hints)
    return True, None


@frappe.whitelist(methods=["GET"])
def setup_checklist() -> list[dict]:
    """The first-run steps, each with whether it is done."""
    _require_admin()
    settings = frappe.get_cached_doc("Lumen Chat Settings")
    users = frappe.db.count("Has Role", {"role": ["in", ["Assistant User", "Assistant Admin"]]})
    index_ok, index_hint = _app_knowledge_index()
    token_ok, token_hint = _token_optimization()
    oauth_ok, oauth_hint = _oauth_migration_hint()
    steps: list[tuple[str, bool, str | None]] = [
        (_("Add a model provider key in Lumen Chat Settings"), _provider() == "ok", None),
        (_("Give users the Assistant User or Assistant Admin role"), bool(users), None),
        (
            _("Set daily limits"),
            bool(settings.user_daily_token_limit or settings.user_daily_cost_limit),
            None,
        ),
        (_("Build the app knowledge index (how-to / source search)"), index_ok, index_hint),
        (_("Keep Classic token mode off (tier routing)"), token_ok, token_hint),
        (_("Run chat turns as background jobs (recommended for production)"), _turns_are_queued(), None),
        (_("Configure OAuth metadata for MCP clients (Frappe v15)"), oauth_ok, oauth_hint),
        (
            _("Send a test message in chat"),
            bool(frappe.db.exists("Lumen Chat Usage Log", {"purpose": "turn", "success": 1})),
            None,
        ),
    ]
    out = []
    for step, done, hint in steps:
        row = {"step": step, "done": done}
        if hint and not done:
            row["hint"] = hint
        out.append(row)
    return out
