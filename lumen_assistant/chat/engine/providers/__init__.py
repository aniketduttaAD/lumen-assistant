# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Model providers. ``get_provider()`` is the one place that picks one.

Lumen Chat Settings chooses Gemini (the default, also used when the setting is empty) or
OpenRouter. Voice (faster-whisper) and OCR (RapidOCR) run locally and use neither.
"""

import frappe

OPENROUTER = "OpenRouter"


def get_provider():
    if frappe.db.get_single_value("Lumen Chat Settings", "llm_provider") == OPENROUTER:
        from lumen_assistant.chat.engine.providers.openrouter import OpenRouterProvider

        return OpenRouterProvider()
    from lumen_assistant.chat.engine.providers.gemini import GeminiProvider

    return GeminiProvider()


def get_backup_provider(primary: str):
    """The other provider, when the site has switched backup on and set its key; else None."""
    settings = frappe.get_cached_doc("Lumen Chat Settings")
    if not settings.get("use_backup_provider"):
        return None
    other = "openrouter" if primary == "gemini" else "gemini"
    if not settings.get_password(f"{other}_api_key", raise_exception=False):
        return None
    if other == "openrouter":
        from lumen_assistant.chat.engine.providers.openrouter import OpenRouterProvider

        return OpenRouterProvider()
    from lumen_assistant.chat.engine.providers.gemini import GeminiProvider

    return GeminiProvider()
