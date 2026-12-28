# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""The Your Lumen powers every site shows, unless Lumen Chat sends its own.

Every user with Lumen Chat gets the Your Lumen ring and its four powers out of the box. When Lumen Chat's
capabilities carry a ``discovery`` block (its own wording, order, or the ring switched off),
that block wins.
"""

from frappe import _


def with_default_discovery(capabilities: dict) -> dict:
    """Add the default Your Lumen powers to a capabilities response when Lumen Chat sent none.

    Both capabilities endpoints use this: init on boot, and get_capabilities, which the chat
    page calls again afterwards and whose answer replaces the first one.
    """
    if not capabilities.get("discovery"):
        return {**capabilities, "discovery": default_discovery_capability()}
    return capabilities


def default_discovery_capability() -> dict:
    """The ``capabilities.discovery`` block, in the shape Lumen Chat sends it, in the user's language."""
    return {
        "progress_enabled": True,
        "powers": [
            {"id": "setup", "label": _("Set up Lumen")},
            {"id": "ask", "label": _("Ask your data"), "description": _("Get your first answer")},
            {
                "id": "templates",
                "label": _("Prompt templates"),
                "description": _("Ask a ready-made question"),
            },
            {"id": "pages", "label": _("Pages"), "description": _("Keep an answer as a live report")},
        ],
    }
