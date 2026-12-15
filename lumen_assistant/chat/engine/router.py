# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Which Gemini model answers a turn, and what happens when it fails."""

from __future__ import annotations

import frappe
from frappe.utils import cint

from lumen_assistant.chat.engine import constants

PREFERENCES = "Lumen Chat User Preferences"


def default_model() -> str:
    """The site's default as a concrete model (``auto`` and unknown values read as the built-in default)."""
    model = frappe.db.get_value("Lumen Chat Settings", "Lumen Chat Settings", "default_model")
    return model if model in constants.MODELS else constants.DEFAULT_MODEL


def preferred_model(user: str) -> str:
    """The user's picker choice, ``auto``, or the site default when they never chose."""
    choice = frappe.db.get_value(PREFERENCES, user, "selected_model")
    if choice == constants.AUTO or choice in constants.MODELS:
        return choice
    site = frappe.db.get_value("Lumen Chat Settings", "Lumen Chat Settings", "default_model")
    return constants.AUTO if site == constants.AUTO else default_model()


def set_preferred_model(user: str, model_id: str | None) -> None:
    from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
        LumenChatUserPreferences,
    )

    if model_id and model_id != constants.AUTO and model_id not in constants.MODELS:
        frappe.throw(frappe._("Unknown model: {0}").format(model_id))
    prefs = LumenChatUserPreferences.get_or_create_preferences(user)
    prefs.db_set("selected_model", model_id or None)


def thinking_level(model: str, reasoning_effort: str | None, thinking_enabled: bool | None) -> str | None:
    levels = constants.MODELS[model]["thinking_levels"]
    if thinking_enabled is False or reasoning_effort == "off":
        return levels[0]
    effort = {"xhigh": "high", "max": "high"}.get(reasoning_effort, reasoning_effort)
    if effort in levels:
        return effort
    return None  # the model's own default


def fallback_of(model: str) -> str | None:
    return constants.MODELS.get(model, {}).get("fallback")


def first_available(model: str) -> str:
    """``model`` unless its breaker is open; then the first fallback whose breaker is closed."""
    seen = set()
    current = model
    while current and current not in seen:
        if not is_open(current):
            return current
        seen.add(current)
        current = fallback_of(current)
    return model  # every breaker open: try the asked model anyway rather than refuse


# ── Circuit breaker (Redis, per model) ───────────────────────────────────────


def _key(model: str, what: str) -> str:
    return f"lumen_breaker:{what}:{model}"


def is_open(model: str) -> bool:
    return bool(frappe.cache.get_value(_key(model, "open"), expires=True))


def record_failure(model: str) -> bool:
    """Count a transport/429/5xx failure; returns True when this one opened the breaker."""
    failures = cint(frappe.cache.get_value(_key(model, "failures"), expires=True)) + 1
    frappe.cache.set_value(
        _key(model, "failures"), failures, expires_in_sec=constants.BREAKER_OPEN_SECONDS * 5
    )
    if failures >= constants.BREAKER_FAILURES:
        frappe.cache.set_value(_key(model, "open"), 1, expires_in_sec=constants.BREAKER_OPEN_SECONDS)
        frappe.cache.delete_value(_key(model, "failures"))
        return True
    return False


def record_success(model: str) -> None:
    frappe.cache.delete_value(_key(model, "failures"))


def list_models() -> dict:
    """The picker's payload, in the shape ``api/models.get_available_models`` returns."""
    default = default_model()
    models = []
    for model_id, spec in constants.MODELS.items():
        levels = list(spec["thinking_levels"])
        models.append(
            {
                "model_id": model_id,
                "display_name": spec["label"],
                "provider": "google",
                "tier": spec["tier"],
                "tier_rank": 1,
                "context_window": spec["context_window"],
                "max_output": spec["max_output"],
                "supports_vision": spec["vision"],
                "thinking_effective": True,
                # "off" runs at the lowest level a model accepts; only Flash-Lite goes down to minimal.
                "reasoning_levels": ["off", *[lvl for lvl in levels if lvl != "minimal"]],
                "reasoning_off_floor": "minimal" not in levels,
                "is_default": model_id == default,
                "available": not is_open(model_id),
            }
        )
    return {
        "models": models,
        "default_model": default,
        "max_tier_rank": 999,
        "auto_mode": {
            "enabled": True,
            "model_id": constants.AUTO,
            "description": frappe._(
                "Picks a model for each message: fast for short questions, stronger for work."
            ),
            "fallback_chain_length": len(constants.MODELS),
        },
    }
