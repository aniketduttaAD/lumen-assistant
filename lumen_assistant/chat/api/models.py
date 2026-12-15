# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""AI model listing and preference management (the Gemini models in engine/constants.py)."""

import frappe
from frappe import _

from lumen_assistant.chat.engine import constants, router

PREFERENCES_DOCTYPE = "Lumen Chat User Preferences"
MAX_MODEL_ID_LENGTH = 140


def _saved_model() -> str:
    """The session user's saved model choice ("" when none, or before the column is migrated)."""
    if not frappe.db.has_column(PREFERENCES_DOCTYPE, "selected_model"):
        return ""
    return frappe.db.get_value(PREFERENCES_DOCTYPE, frappe.session.user, "selected_model") or ""


def usable_saved_model() -> str:
    """The saved model when it is still offered ("" otherwise); "auto" always passes."""
    saved = _saved_model()
    return saved if saved == constants.AUTO or saved in constants.MODELS else ""


@frappe.whitelist(methods=["GET"])
def get_available_models():
    """
    The models users can pick, grouped by tier, with the site default and the user's choice.

    Returns:
            dict: {success, models, models_by_tier, max_tier_rank, default_model,
                   selected_model ("" when the user has not chosen), auto_mode}
    """
    result = router.list_models()
    models_by_tier: dict[str, list] = {}
    for model in result["models"]:
        models_by_tier.setdefault(model.get("tier", "Standard"), []).append(model)
    return {
        "success": True,
        "models": result["models"],
        "models_by_tier": models_by_tier,
        "max_tier_rank": result.get("max_tier_rank", 999),
        "default_model": result.get("default_model"),
        "selected_model": usable_saved_model(),
        "auto_mode": result.get("auto_mode"),
    }


@frappe.whitelist(methods=["POST"])
def set_preferred_model(model_id: str | None = None):
    """Save the session user's preferred model ("auto", a model id, or empty to clear)."""
    router.set_preferred_model(frappe.session.user, model_id or None)
    return {"success": True}


@frappe.whitelist(methods=["POST"])
def set_selected_model(model_id: str) -> dict:
    """
    Save the session user's model choice so it follows them across browsers.

    Args:
            model_id: "auto", a model id, or "" to clear

    Returns:
            dict: {"success": True, "selected_model": str}
    """
    model_id = (model_id or "").strip()
    if len(model_id) > MAX_MODEL_ID_LENGTH:
        frappe.throw(
            _("A model id can be at most {0} characters.").format(MAX_MODEL_ID_LENGTH),
            frappe.ValidationError,
        )
    router.set_preferred_model(frappe.session.user, model_id or None)
    return {"success": True, "selected_model": model_id}
