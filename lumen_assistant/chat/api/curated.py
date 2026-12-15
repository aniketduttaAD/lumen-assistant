"""Curated-suggestion cache + background regeneration (stale-while-revalidate).

The landing endpoint serves ONLY from this cache — it never blocks on the model.
A cache miss enqueues one deduplicated background job per user.
"""

import hashlib

import frappe

from lumen_assistant.chat.api.suggestion_signals import gather_suggestion_signals
from lumen_assistant.chat.home_preferences import load_home_preferences

CACHE_TTL = 86400  # 24h
# An empty or failed generation (model error, timeout) is remembered briefly,
# so a home page that keeps missing does not queue a fresh job on every visit.
NEGATIVE_TTL = 900


def _cache_key(user: str) -> str:
    return f"lumen_curated_sugg:{user}"


def curated_row_name(text: str) -> str:
    return f"curated_{hashlib.sha1(text.encode()).hexdigest()[:8]}"


def get_cached_curated(user: str) -> list:
    cached = frappe.cache.get_value(_cache_key(user))
    if not isinstance(cached, dict):
        return []
    suggestions = cached.get("suggestions")
    return suggestions if isinstance(suggestions, list) else []


def schedule_regeneration_if_stale(user: str) -> None:
    if frappe.cache.get_value(_cache_key(user)) is not None:
        return
    frappe.enqueue(
        "lumen_assistant.chat.api.curated.regenerate_curated_suggestions",
        queue="short",
        deduplicate=True,
        job_id=f"curated-sugg-{user}",
        for_user=user,
    )


def _personalisation_enabled(user: str) -> bool:
    try:
        return load_home_preferences(user)["show_personalized_suggestions"]
    except Exception:
        # Fail closed: an unreadable preference must not trigger generation.
        return False


def regenerate_curated_suggestions(for_user: str) -> None:
    """Background job: gather local signals, ask the fast model, cache the result.

    frappe.enqueue reserves the `user` kwarg — hence `for_user`. A job queued before the user
    switched personalised suggestions off must not spend AI, so the preference is re-read here.
    """
    if not _personalisation_enabled(for_user):
        return
    try:
        signals = gather_suggestion_signals(for_user)
        res = _generate(for_user, signals)
    except Exception:
        frappe.log_error(
            title=f"Curated suggestions failed: {for_user}",
            message=frappe.get_traceback(),
        )
        # A refusal or timeout is cached like an empty result: otherwise the
        # cache stays empty and every home load queues the same failing job.
        res = None

    suggestions = (res or {}).get("suggestions") or []
    frappe.cache.set_value(
        _cache_key(for_user),
        {"suggestions": suggestions, "generated_at": (res or {}).get("generated_at")},
        expires_in_sec=CACHE_TTL if suggestions else NEGATIVE_TTL,
    )


def _generate(user: str, signals: dict) -> dict:
    """Up to 4 prompts this user would likely ask next, from their own recent activity."""
    import json

    from frappe.utils import now_datetime

    from lumen_assistant.chat.engine.tokens import gateway

    prompt = (
        "From this user's recent activity in their ERP, suggest up to 4 short things they might ask the assistant "
        "next. Answer with a JSON array of objects with keys text (max 60 chars), subtext (max 60 chars) and "
        "category (one word). JSON only.\n\n" + json.dumps(signals, default=str)[:8000]
    )
    text = gateway.short("suggestion", user=user, prompt=prompt)
    start, end = text.find("["), text.rfind("]")
    items = json.loads(text[start : end + 1]) if start >= 0 and end > start else []
    suggestions = [
        {
            "text": str(i.get("text", ""))[:80],
            "subtext": str(i.get("subtext", ""))[:80],
            "category": i.get("category"),
        }
        for i in items
        if isinstance(i, dict) and i.get("text")
    ][:4]
    return {"suggestions": suggestions, "generated_at": str(now_datetime())}
