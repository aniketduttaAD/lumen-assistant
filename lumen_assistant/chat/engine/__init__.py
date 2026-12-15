# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Lumen Chat's in-site engine: Gemini turns, tools, token accounting and app knowledge."""


def get_chat_backend():
    """The chat backend every endpoint talks to (replaces the old hosted client)."""
    from lumen_assistant.chat.engine.client import LocalAssistantEngine

    return LocalAssistantEngine()
