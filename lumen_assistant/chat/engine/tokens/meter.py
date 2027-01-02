"""Every call: check ceilings, reserve, call, settle with reported usage, record.

Daily counters live in Redis (tokens, and money in micro-USD) and are rebuilt from the Usage Log
after a flush. Cost is what limits are about; token counts are kept for display and for sites that
set token limits.
"""

import time
from dataclasses import dataclass

import frappe
from frappe import _
from frappe.query_builder import DocType
from frappe.query_builder.functions import Coalesce, Count, Max, Sum
from frappe.utils import add_days, cint, flt, get_datetime, getdate, now_datetime, today

from lumen_assistant.chat.engine import constants
from lumen_assistant.chat.engine.tokens import policy

USAGE_LOG = "Lumen Chat Usage Log"
MICRO = 1_000_000
_DAY_SECONDS = 26 * 60 * 60  # a little over a day, so the key outlives midnight in any timezone

# Checks every counter and increments them all only when every one has room, so two concurrent
# turns cannot both pass a nearly-used limit. -1: a counter is missing (rebuild it);
# -2 - i: counter i is over its limit. ARGV: ttl, then (amount, limit) per key.
_RESERVE_LUA = """
for i, key in ipairs(KEYS) do
  if redis.call('EXISTS', key) == 0 then return -1 end
end
for i, key in ipairs(KEYS) do
  local amount = tonumber(ARGV[2 * i])
  local limit = tonumber(ARGV[2 * i + 1])
  if limit > 0 and tonumber(redis.call('GET', key)) + amount > limit then return -2 - (i - 1) end
end
for i, key in ipairs(KEYS) do
  redis.call('INCRBY', key, tonumber(ARGV[2 * i]))
  redis.call('EXPIRE', key, tonumber(ARGV[1]))
end
return 0
"""
_COUNTERS = ("user_tokens", "site_tokens", "user_cost", "site_cost")


class LimitReached(Exception):
    """A ceiling or the per-minute request limit would be passed; no call is made."""

    def __init__(self, message: str, code: str, retry_after: int | None = None):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after


@dataclass(frozen=True)
class Reservation:
    user: str
    tokens: int = 0
    cost_micro: int = 0


# ── Cost ─────────────────────────────────────────────────────────────────────


def prices(model: str) -> dict:
    """USD per million tokens. Site prices (Lumen Chat Settings.model_prices_json) win, so a price
    change needs no release; OpenRouter normally reports the billed cost itself."""
    site = frappe.get_cached_doc(policy.SETTINGS).get("model_prices_json")
    if site:
        try:
            entry = frappe.parse_json(site).get(model)
        except (ValueError, AttributeError):
            entry = None
        if entry and "price_input" in entry:
            return {k: flt(entry.get(k)) for k in ("price_input", "price_cached", "price_output")}
    return constants.MODELS.get(model) or constants.MODELS[constants.DEFAULT_MODEL]


def cost_of(model: str, usage: dict) -> float:
    """Cached input is billed at the cached rate; thinking at the output rate."""
    p = prices(model)
    prompt = usage.get("prompt", 0)
    cached = usage.get("cached", 0)
    output = usage.get("completion", 0) + usage.get("thinking", 0)
    tool_prompt = usage.get("tool_prompt", 0)
    return round(
        (
            (prompt - cached + tool_prompt) * p["price_input"]
            + cached * p["price_cached"]
            + output * p["price_output"]
        )
        / MICRO,
        8,
    )


# ── Counters ─────────────────────────────────────────────────────────────────


def _day_key_name(counter: str, user: str) -> str:
    scope = f"user:{user}" if counter.startswith("user") else "site"
    unit = "tokens" if counter.endswith("tokens") else "cost"
    return f"lumen_{unit}:{today()}:{scope}"


def _day_key(counter: str, user: str) -> bytes:
    # Raw redis commands below take the prefixed key.
    return frappe.cache.make_key(_day_key_name(counter, user))


def _used_today(user: str | None) -> tuple[int, float]:
    log = DocType(USAGE_LOG)
    query = (
        frappe.qb.from_(log)
        .select(Coalesce(Sum(log.tokens_total), 0), Coalesce(Sum(log.cost), 0))
        .where(log.timestamp >= get_datetime(today()))
    )
    if user:
        query = query.where(log.user == user)
    tokens, cost = query.run()[0]
    return cint(tokens), flt(cost)


def _rebuild(user: str) -> None:
    """Counters lost (Redis flush/restart): rebuild from today's log, never lowering a live one."""
    user_tokens, user_cost = _used_today(user)
    site_tokens, site_cost = _used_today(None)
    values = (user_tokens, site_tokens, int(user_cost * MICRO), int(site_cost * MICRO))
    for counter, value in zip(_COUNTERS, values, strict=True):
        # _day_key() already calls make_key() for multitenancy; set_value() lacks nx=True.
        frappe.cache.set(_day_key(counter, user), value, ex=_DAY_SECONDS, nx=True)  # nosemgrep: frappe-cache-breaks-multitenancy


def check_rate(user: str) -> None:
    try:
        key = frappe.cache.make_key(f"lumen_rpm:{user}:{int(time.time() // 60)}")
        count = frappe.cache.incr(key)
        if count == 1:
            frappe.cache.expire(key, 60)
    except Exception:
        frappe.log_error(title="Lumen rate counter unavailable")
        raise LimitReached(
            _("Too many messages in the last minute. Please wait a moment."),
            "rate_limited",
            retry_after=60,
        )
    if count > constants.USER_REQUESTS_PER_MINUTE:
        raise LimitReached(
            _("Too many messages in the last minute. Please wait a moment."),
            "rate_limited",
            retry_after=60 - int(time.time()) % 60,
        )


def _limit_error(counter: str) -> LimitReached:
    which = _("your") if counter.startswith("user") else _("this site's")
    kind = _("token") if counter.endswith("tokens") else _("spending")
    tomorrow = get_datetime(add_days(getdate(), 1))
    return LimitReached(
        _("You have reached {0} daily {1} limit. It resets at midnight.").format(which, kind),
        "limit_reached",
        retry_after=max(1, int((tomorrow - now_datetime()).total_seconds())),
    )


def reserve(user: str, tokens: int, cost: float = 0.0) -> Reservation:
    """Reserve an estimate against every daily ceiling; raises ``LimitReached``."""
    limits = policy.daily_limits(user)
    if not any(limits.values()):
        return Reservation(user)
    cost_micro = int(cost * MICRO)
    keys = [_day_key(c, user) for c in _COUNTERS]
    args: list = [_DAY_SECONDS]
    for counter in _COUNTERS:
        money = counter.endswith("cost")
        limit = int(limits[counter] * MICRO) if money else limits[counter]
        args += [cost_micro if money else tokens, limit]
    try:
        for _attempt in range(2):
            result = cint(frappe.cache.eval(_RESERVE_LUA, len(keys), *keys, *args))
            if result == -1:
                _rebuild(user)
                continue
            if result <= -2:
                raise _limit_error(_COUNTERS[-2 - result])
            _maybe_alert(user, limits)
            return Reservation(user, tokens, cost_micro)
    except LimitReached:
        raise
    except Exception:
        frappe.log_error(title="Lumen limit counters unavailable")
        raise LimitReached(
            _("Usage limits cannot be checked right now. Please try again shortly."),
            "limit_reached",
            retry_after=60,
        ) from None
    return Reservation(user)


def settle(reservation: Reservation, tokens: int, cost: float) -> None:
    """Replace the estimate with the actual figures. (0, 0) releases it."""
    _adjust(reservation.user, tokens - reservation.tokens, int(cost * MICRO) - reservation.cost_micro)


def _adjust(user: str, tokens: int, cost_micro: int) -> None:
    try:
        for counter in _COUNTERS:
            delta = cost_micro if counter.endswith("cost") else tokens
            key = _day_key(counter, user)
            if delta and frappe.cache.exists(key, shared=True):
                frappe.cache.incrby(key, delta)
    except Exception:
        frappe.log_error(title="Lumen limit counters unavailable")


# ── Recording ────────────────────────────────────────────────────────────────


def record(
    *,
    user: str,
    session_id: str | None,
    message_id: str | None,
    model: str,
    purpose: str,
    usage: dict,
    reservation: Reservation | None = None,
    is_estimate: bool = False,
    success: bool = True,
    error_message: str | None = None,
    context: dict | None = None,
    **extra,
) -> dict:
    """Write one Usage Log row for one call, fold it into the chat total and settle the counters.

    A failed call with no reported usage passes ``usage={}``: it costs the user nothing.
    ``extra`` holds the observability fields of the log (tier, route_reason, latency_ms, ...).
    """
    context = context or {}
    cost = usage["cost_usd"] if usage.get("cost_usd") is not None else cost_of(model, usage)
    row = frappe.get_doc(
        {
            "doctype": USAGE_LOG,
            "user": user,
            "session_id": session_id,
            "message_id": message_id,
            "timestamp": now_datetime(),
            "model": model,
            "purpose": purpose,
            "tokens_prompt": usage.get("prompt", 0),
            "tokens_cached": usage.get("cached", 0),
            "tokens_completion": usage.get("completion", 0),
            "tokens_thinking": usage.get("thinking", 0),
            "tokens_tool_prompt": usage.get("tool_prompt", 0),
            "tokens_total": usage.get("total", 0),
            "is_estimate": 1 if is_estimate else 0,
            "cost": cost,
            "success": 1 if success else 0,
            "error_message": (error_message or "")[:500] or None,
            "context_type": context.get("context_type"),
            "context_doctype": context.get("doctype"),
            "context_name": context.get("docname"),
            **extra,
        }
    )
    # The relay job runs as the user; the row is the system's record of their call.
    row.insert(ignore_permissions=True)
    if session_id:
        _add_to_conversation(session_id, usage.get("total", 0), cost)
    settle(reservation or Reservation(user), usage.get("total", 0), cost)
    return {"name": row.name, "cost": cost}


def _add_to_conversation(session_id: str, tokens: int, cost: float) -> None:
    conv = DocType("Lumen Chat Conversation")
    (
        frappe.qb.update(conv)
        .set(conv.tokens_total, Coalesce(conv.tokens_total, 0) + tokens)
        .set(conv.cost, Coalesce(conv.cost, 0) + cost)
        .where(conv.session_id == session_id)
    ).run()


def _message_totals_row(message_id: str, *, include_all_purposes: bool) -> dict:
    log = DocType(USAGE_LOG)
    query = frappe.qb.from_(log).select(
        Coalesce(Sum(log.tokens_prompt), 0).as_("tokens_prompt"),
        Coalesce(Sum(log.tokens_cached), 0).as_("tokens_cached"),
        Coalesce(Sum(log.tokens_completion), 0).as_("tokens_completion"),
        Coalesce(Sum(log.tokens_thinking), 0).as_("tokens_thinking"),
        Coalesce(Sum(log.tokens_tool_prompt), 0).as_("tokens_tool_prompt"),
        Coalesce(Sum(log.tokens_total), 0).as_("tokens_total"),
        Coalesce(Sum(log.cost), 0).as_("cost"),
        Coalesce(Max(log.is_estimate), 0).as_("is_estimate"),
        Count(log.name).as_("calls"),
    )
    query = query.where(log.message_id == message_id)
    if not include_all_purposes:
        query = query.where(log.purpose == "turn")
    row = query.run(as_dict=True)
    return row[0] if row else {}


def message_totals(message_id: str, *, include_all_purposes: bool = False) -> dict:
    """Per-message token and cost totals from the Usage Log.

    By default only ``turn`` rows count (one assistant message's model loop).
    Set ``include_all_purposes`` to fold compaction and suggestion tied to the
    same ``message_id`` into the totals shown on the message row and in reports.
    """
    totals = _message_totals_row(message_id, include_all_purposes=include_all_purposes)
    return {
        k: (float(v) if k == "cost" else cint(v))
        for k, v in totals.items()
        if k in totals
    }


def message_usage_breakdown(message_id: str) -> list[dict]:
    """One aggregated row per ``purpose`` for a message (for detail APIs)."""
    log = DocType(USAGE_LOG)
    rows = (
        frappe.qb.from_(log)
        .select(
            log.purpose,
            Count(log.name).as_("calls"),
            Coalesce(Sum(log.tokens_prompt), 0).as_("tokens_prompt"),
            Coalesce(Sum(log.tokens_cached), 0).as_("tokens_cached"),
            Coalesce(Sum(log.tokens_completion), 0).as_("tokens_completion"),
            Coalesce(Sum(log.tokens_thinking), 0).as_("tokens_thinking"),
            Coalesce(Sum(log.tokens_tool_prompt), 0).as_("tokens_tool_prompt"),
            Coalesce(Sum(log.tokens_total), 0).as_("tokens_total"),
            Coalesce(Sum(log.cost), 0).as_("cost"),
            Coalesce(Max(log.is_estimate), 0).as_("is_estimate"),
        )
        .where(log.message_id == message_id)
        .groupby(log.purpose)
        .orderby(log.purpose)
    ).run(as_dict=True)
    for row in rows:
        row["cost"] = flt(row.get("cost"))
        for key in (
            "calls",
            "tokens_prompt",
            "tokens_cached",
            "tokens_completion",
            "tokens_thinking",
            "tokens_tool_prompt",
            "tokens_total",
            "is_estimate",
        ):
            row[key] = cint(row.get(key))
    return rows


def chat_cost(session_id: str) -> float:
    return flt(frappe.db.get_value("Lumen Chat Conversation", {"session_id": session_id}, "cost"))


# ── Alerts and status ────────────────────────────────────────────────────────


def _maybe_alert(user: str, limits: dict) -> None:
    for counter in ("site_tokens", "site_cost"):
        money = counter.endswith("cost")
        limit = int(limits[counter] * MICRO) if money else limits[counter]
        if not limit:
            continue
        used = cint(frappe.cache.get_value(_day_key_name(counter, user)))
        if used * 100 < limit * constants.ALERT_AT_PERCENT:
            continue
        flag = frappe.cache.make_key(f"lumen_alerted:{today()}:{counter}")
        # flag already uses make_key() for multitenancy; set_value() lacks nx=True.
        if not frappe.cache.set(flag, 1, ex=_DAY_SECONDS, nx=True):  # nosemgrep: frappe-cache-breaks-multitenancy
            continue
        frappe.enqueue(
            "lumen_assistant.chat.engine.tokens.meter.send_limit_alert",
            used=f"${used / MICRO:,.2f}" if money else f"{used:,}",
            limit=f"${limit / MICRO:,.2f}" if money else f"{limit:,}",
            enqueue_after_commit=True,
        )


def send_limit_alert(used: str, limit: str) -> None:
    from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

    managers = [
        u
        for u in frappe.get_all(
            "Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent"
        )
        if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
    ] or ["Administrator"]
    enqueue_create_notification(
        list(set(managers)),
        {
            "type": "Alert",
            "subject": _("Lumen Chat has used {0}% of today's limit ({1} of {2}).").format(
                constants.ALERT_AT_PERCENT, used, limit
            ),
            "document_type": "Lumen Chat Settings",
            "document_name": "Lumen Chat Settings",
        },
    )


def allowance(status: dict) -> tuple[float, float, str]:
    """(used, limit, unit) of whichever daily limit of this user is closest to running out; a
    limit of -1 means there is none. A site may cap money, tokens, or both."""
    options = [
        (used, limit, unit)
        for used, limit, unit in (
            (status["user_used"], status["user_limit"], "tokens"),
            (status["user_cost"], status["user_cost_limit"], "usd"),
        )
        if limit
    ]
    if not options:
        return status["user_used"], -1, "tokens"
    return max(options, key=lambda o: o[0] / o[1])


def daily_status(user: str) -> dict:
    """Today's use against the daily limits, for usage screens (0 limit = unlimited)."""
    limits = policy.daily_limits(user)
    user_tokens, user_cost = _used_today(user)
    site_tokens, site_cost = _used_today(None)
    return {
        "user_used": user_tokens,
        "user_limit": limits["user_tokens"],
        "site_used": site_tokens,
        "site_limit": limits["site_tokens"],
        "user_cost": round(user_cost, 4),
        "user_cost_limit": limits["user_cost"],
        "site_cost": round(site_cost, 4),
        "site_cost_limit": limits["site_cost"],
    }
