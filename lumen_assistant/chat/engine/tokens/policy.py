"""All limits, tiers and model settings. Values are starting points; tune them from the usage log."""

from dataclasses import dataclass

import frappe
from frappe.utils import cint, flt

from lumen_assistant.chat.engine import constants

SETTINGS = "Lumen Chat Settings"
OPENROUTER = "OpenRouter"

UTILITY, FAST, WORK, DEEP = "utility", "fast", "work", "deep"
TIER_ORDER = (FAST, WORK, DEEP)
# Purposes that are not a chat turn. Each has its own output cap.
PURPOSE_OUTPUT_CAPS = {"suggestion": 300, "summary": 1_024, "compaction": 2_048}


@dataclass(frozen=True)
class Tier:
    name: str
    gemini_model: str
    thinking: str
    input_budget: int
    output_cap: int
    typical_output: int  # reserved against ceilings; the cap would block users who still have room


TIERS = {
    UTILITY: Tier(UTILITY, "gemini-3.5-flash-lite", "minimal", 32_000, 2_048, 500),
    FAST: Tier(FAST, "gemini-3.5-flash-lite", "minimal", 16_000, 2_048, 600),
    WORK: Tier(WORK, "gemini-4-hydrogen", "low", 64_000, 8_192, 2_000),
    DEEP: Tier(DEEP, "gemini-4-neon", "medium", 128_000, 16_384, 5_000),
}

# Which tier a model the user picked behaves as (budgets and caps).
MODEL_TIERS = {
    "gemini-3.5-flash-lite": FAST,
    "gemini-4-hydrogen": WORK,
    "gemini-4-neon": DEEP,
    "gemini-4-carbon": DEEP,
}
RESTRICTED_MODELS = {"gemini-4-carbon": "carbon_model_roles"}  # setting that lists allowed roles

# Budget slices (tokens). Tool results and file text are cut at these, always with a note.
TOOL_RESULT_TOKENS = 1_500
TURN_TOOL_TOKENS = 6_000
HISTORY_TOKENS = 24_000
HISTORY_TARGET_TOKENS = 12_000  # compact down to this, in one step, so the prefix stays stable
SUMMARY_TOKENS = 2_000
CHAT_MEMORY_TOKENS = 700
FIXED_PREFIX_TOKENS = 10_000  # rules and user block; skills, then memories, give way
FILE_TOKENS = 8_000
FILES_TOTAL_TOKENS = 12_000

RETRY_AFTER_CAP_SECONDS = 10
MAX_RETRIES = 2
DEFAULT_TURN_COST_USD = {FAST: 0.50, WORK: 0.50, DEEP: 2.00}
DEFAULT_CHAT_WARN_USD = 3.0

# Classic mode (Lumen Chat Settings.classic_token_mode) switches off tier budgets, tool-result
# stubs, block compaction and sticky tiers, so a site can go back while it compares quality.
CLASSIC_INPUT_BUDGET = 960_000
CLASSIC_OUTPUT_CAP = 65_536
CLASSIC_HISTORY_TOKENS = 40_000
CLASSIC_TOOL_RESULT_TOKENS = 3_000
CLASSIC_TURN_TOOL_TOKENS = 40_000


def _settings():
    return frappe.get_cached_doc(SETTINGS)


def _get(fieldname, default=None):
    value = _settings().get(fieldname)
    return default if value in (None, "") else value


def provider_name() -> str:
    return "openrouter" if _get("llm_provider") == OPENROUTER else "gemini"


def classic() -> bool:
    return bool(cint(_get("classic_token_mode", 0)))


def model_spec(model: str | None) -> dict:
    """What is known about a model: the catalogue entry, with the site's own entry
    (Lumen Chat Settings.model_prices_json) on top. That is how an OpenRouter model gets its
    ``context_window``, ``max_output`` and ``vision``."""
    spec = dict(constants.MODELS.get(model or "") or {})
    site = _get("model_prices_json")
    if site and model:
        try:
            spec.update(frappe.parse_json(site).get(model) or {})
        except (ValueError, TypeError, AttributeError):
            pass
    return spec


def sees_images(model: str) -> bool:
    return bool(model_spec(model).get("vision", True))


def input_budget(tier: str, model: str | None = None) -> int:
    budget = CLASSIC_INPUT_BUDGET if classic() else TIERS[tier].input_budget
    window = cint(model_spec(model).get("context_window"))
    return max(1_000, min(budget, window - output_cap(tier, model))) if window else budget


def output_cap(tier: str, model: str | None = None) -> int:
    cap = CLASSIC_OUTPUT_CAP if classic() else TIERS[tier].output_cap
    limit = cint(model_spec(model).get("max_output"))
    return min(cap, limit) if limit else cap


def history_limits() -> tuple[int, int]:
    """(compact when history passes this, compact down to this)."""
    if classic():
        return CLASSIC_HISTORY_TOKENS, CLASSIC_HISTORY_TOKENS // 2
    return HISTORY_TOKENS, HISTORY_TARGET_TOKENS


def tool_limits() -> tuple[int, int]:
    """(tokens per tool result, tokens of tool results per turn)."""
    if classic():
        return CLASSIC_TOOL_RESULT_TOKENS, CLASSIC_TURN_TOOL_TOKENS
    configured = cint(_get("tool_result_token_limit", 0))
    per_result = max(500, min(16_000, configured)) if configured > 0 else TOOL_RESULT_TOKENS
    return per_result, TURN_TOOL_TOKENS


def lean_core_tools() -> bool:
    return bool(cint(_get("lean_core_tools", 1)))


def skills_index_max_chars() -> int:
    if classic():
        return constants.SKILLS_INDEX_MAX_CHARS
    configured = cint(_get("skills_index_max_chars", 0))
    return max(1_000, min(12_000, configured)) if configured > 0 else constants.SKILLS_INDEX_MAX_CHARS


def openrouter_model(tier: str) -> str:
    from lumen_assistant.chat.engine.providers.openrouter import DEFAULT_MODEL

    default = (_get("openrouter_model") or "").strip() or DEFAULT_MODEL
    field = {
        UTILITY: "openrouter_model_fast",
        FAST: "openrouter_model_fast",
        DEEP: "openrouter_model_deep",
    }.get(tier)
    return (_get(field) or "").strip() if field and _get(field) else default


def openrouter_fallbacks() -> list[str]:
    raw = _get("openrouter_fallback_models", "")
    return [m.strip() for m in str(raw).replace("\n", ",").split(",") if m.strip()]


def tier_model(tier: str, provider: str | None = None) -> str:
    if (provider or provider_name()) == "openrouter":
        return openrouter_model(tier)
    return TIERS[tier].gemini_model


def _role_list(fieldname: str, default: str = "") -> set[str]:
    raw = _get(fieldname, default)
    return {r.strip() for r in str(raw).replace("\n", ",").split(",") if r.strip()}


def may_use_tier(user: str, tier: str) -> bool:
    """Deep can be limited to roles; an empty list means everyone."""
    allowed = _role_list("deep_tier_roles") if tier == DEEP else set()
    return not allowed or bool(allowed & set(frappe.get_roles(user)))


def may_use_model(user: str, model: str) -> bool:
    if not may_use_tier(user, MODEL_TIERS.get(model, WORK)):
        return False
    field = RESTRICTED_MODELS.get(model)
    if not field:
        return True
    return bool(_role_list(field, "System Manager") & set(frappe.get_roles(user)))


def turn_cost_limit(tier: str) -> float:
    field = "turn_cost_limit_deep" if tier == DEEP else "turn_cost_limit_work"
    return flt(_get(field)) or DEFAULT_TURN_COST_USD[DEEP if tier == DEEP else WORK]


def chat_cost_warning() -> float:
    return flt(_get("chat_cost_warning")) or DEFAULT_CHAT_WARN_USD


def max_tool_steps() -> int:
    return min(50, cint(_get("max_tool_steps")) or constants.MAX_TOOL_ITERATIONS)


def suggested_replies() -> bool:
    return bool(cint(_get("enable_suggested_replies", 0)))


def daily_limits(user: str) -> dict:
    """Token and USD ceilings per day; 0 means unlimited. A role limit replaces the per-user one
    with the largest limit among the user's roles."""
    values = (
        frappe.db.get_value(
            SETTINGS,
            SETTINGS,
            [
                "user_daily_token_limit",
                "site_daily_token_limit",
                "user_daily_cost_limit",
                "site_daily_cost_limit",
                "role_daily_cost_limits",
            ],
            as_dict=True,
        )
        or frappe._dict()
    )
    user_cost = flt(values.get("user_daily_cost_limit"))
    by_role = parse_role_limits(values.get("role_daily_cost_limits"))
    if by_role:
        matched = [by_role[r] for r in frappe.get_roles(user) if r in by_role]
        if matched:
            user_cost = 0.0 if 0 in matched else max(matched)
    return {
        "user_tokens": cint(values.get("user_daily_token_limit")),
        "site_tokens": cint(values.get("site_daily_token_limit")),
        "user_cost": user_cost,
        "site_cost": flt(values.get("site_daily_cost_limit")),
    }


def parse_role_limits(raw: str | None) -> dict[str, float]:
    """``Role = 5.00`` lines. A line that does not parse is ignored here and refused on save."""
    limits = {}
    for line in (raw or "").splitlines():
        role, sep, amount = line.partition("=")
        if sep and role.strip():
            try:
                limits[role.strip()] = max(0.0, float(amount))
            except ValueError:
                continue
    return limits


def validate() -> None:
    """Fail loudly at import when the tables disagree with the model catalogue."""
    for tier in TIERS.values():
        spec = constants.MODELS[tier.gemini_model]
        assert tier.output_cap <= spec["max_output"], tier.name
        assert tier.input_budget + tier.output_cap <= spec["context_window"], tier.name
    assert HISTORY_TARGET_TOKENS < HISTORY_TOKENS
    assert TOOL_RESULT_TOKENS <= TURN_TOOL_TOKENS


validate()
