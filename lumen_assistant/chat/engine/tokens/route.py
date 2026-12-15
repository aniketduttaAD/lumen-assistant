"""Choose tier and model for a turn, with a reason code. No request is built here."""

import unicodedata
from dataclasses import dataclass

import frappe
from frappe.utils import cint

from lumen_assistant.chat.engine import constants, router
from lumen_assistant.chat.engine.tokens import policy

_FAST_STREAK_KEY = "lumen_chat_fast_streak:{session_id}"
_FAST_STREAK_TTL = 7 * 24 * 3600

# Whole messages only, never substrings: anything else is treated as work, because a wrong
# "fast" answer costs a second call and the user's trust.
_SMALL_TALK = frozenset(
    "hi|hello|hey|hii|yo|thanks|thank you|thankyou|thx|ty|good morning|good afternoon|good evening|"
    "good night|bye|goodbye|great thanks|ok thanks|okay thanks|namaste|hola|gracias|merci|shukran|"
    "नमस्ते|धन्यवाद|مرحبا|شكرا".split("|")
)
_HIGH_EFFORT = ("high", "xhigh", "max")


@dataclass(frozen=True)
class Signals:
    message: str = ""
    has_attachment: bool = False
    has_page: bool = False
    effort: str | None = None


@dataclass(frozen=True)
class Decision:
    tier: str
    model: str
    reason: str
    note: str | None = None  # shown to the user when they did not get what they asked for


def is_small_talk(message: str) -> bool:
    cleaned = "".join(ch for ch in (message or "").lower() if unicodedata.category(ch)[0] in "LMNZ")
    words = " ".join(cleaned.split())
    for suffix in (" lumen", " there"):
        words = words.removesuffix(suffix)
    return words in _SMALL_TALK


def read_fast_streak(session_id: str | None) -> int:
    if not session_id:
        return 0
    return cint(frappe.cache.get_value(_FAST_STREAK_KEY.format(session_id=session_id)) or 0)


def update_fast_streak(session_id: str | None, signals: Signals) -> None:
    if not session_id:
        return
    key = _FAST_STREAK_KEY.format(session_id=session_id)
    if needed_tier(signals)[0] == policy.FAST:
        frappe.cache.set_value(key, read_fast_streak(session_id) + 1, expires_in_sec=_FAST_STREAK_TTL)
    else:
        frappe.cache.delete_value(key)


def sticky_chat_tier(chat_tier: str | None, session_id: str | None, signals: Signals) -> str | None:
    """Floor from earlier turns, unless enough consecutive fast-classifiable turns warrant step-down."""
    if not chat_tier or policy.classic():
        return chat_tier
    if needed_tier(signals)[0] != policy.FAST:
        return chat_tier
    if read_fast_streak(session_id) >= constants.STICKY_STEPDOWN_FAST_TURNS:
        return None
    return chat_tier


def needed_tier(signals: Signals) -> tuple[str, str]:
    if signals.effort in _HIGH_EFFORT:
        return policy.DEEP, "high_effort"
    if signals.has_attachment:
        return policy.WORK, "attachment"
    if signals.has_page:
        return policy.WORK, "page_context"
    if is_small_talk(signals.message):
        return policy.FAST, "small_talk"
    return policy.WORK, "default"


def higher(first: str, second: str | None) -> str:
    order = policy.TIER_ORDER
    if second not in order:
        return first
    return order[max(order.index(first), order.index(second))]


def next_up(tier: str) -> str | None:
    order = policy.TIER_ORDER
    index = order.index(tier)
    return order[index + 1] if index + 1 < len(order) else None


def decide(requested: str | None, *, user: str, signals: Signals, chat_tier: str | None) -> Decision:
    provider = policy.provider_name()
    model = requested or router.preferred_model(user)
    note = None
    if provider == "gemini" and model not in (None, "", constants.AUTO):
        if model not in constants.MODELS:
            model = router.default_model()
        if policy.may_use_model(user, model):
            tier = policy.MODEL_TIERS.get(model, policy.WORK)
            return Decision(tier, router.first_available(model), "picked")
        note = "model_not_allowed"

    # Under OpenRouter a "Fast" or "Deep" pick is a tier; the model is the one configured for it.
    picked = policy.MODEL_TIERS.get(model) if provider == "openrouter" else None
    if picked and picked != policy.WORK and policy.may_use_tier(user, picked):
        return Decision(picked, policy.tier_model(picked, provider), "picked")

    tier, reason = needed_tier(signals)
    if not policy.classic():
        sticky = higher(tier, chat_tier)
        if sticky != tier:
            tier, reason = sticky, "chat_tier"
    if tier == policy.DEEP and not policy.may_use_tier(user, policy.DEEP):
        tier, reason, note = policy.WORK, "deep_not_allowed", "deep_not_allowed"
    model = policy.tier_model(tier, provider)
    if provider == "gemini":
        model = router.first_available(model)
    return Decision(tier, model, reason, note)


def escalate(user: str, tier: str) -> str | None:
    """The next tier the user may use, or None at the top."""
    up = next_up(tier)
    return up if up and policy.may_use_tier(user, up) else None
