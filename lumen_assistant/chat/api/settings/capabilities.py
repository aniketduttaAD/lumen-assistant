# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Feature flags for the Lumen Chat frontend, decided on this site.

Screens for features the old hosted service provided (billing, packs, marketplace, support tickets, seats,
the knowledge base, user MCP connections, the workflow editor) are switched off here; the
frontend hides their navigation and guards their routes.
"""

from __future__ import annotations

import frappe

from lumen_assistant import __version__


def capabilities() -> dict:
    from lumen_assistant.chat.discovery_defaults import with_default_discovery

    web_search = bool(frappe.db.get_single_value("Lumen Chat Settings", "enable_web_search"))
    return with_default_discovery(
        {
            "billing_enabled": False,
            "available_gateways": [],
            "version": __version__,
            "feedback_v2": True,
            "features": {
                "streaming": True,
                "mcp_servers": False,
                "rag": False,
                "memory": True,
                "billing": False,
                "workflows": True,
                "web_search": web_search,
                "project_documents": False,
                "project_memory": True,
                "auto_approve": True,
                "knowledge_base": False,
                "packs": False,
                "marketplace": False,
                "support_tickets": False,
                "seats": False,
                "knowledge": False,
                "connections": False,
                "workflow_editor": False,
                "registration": False,
                "voice": True,
            },
            "marketplace": {
                "marketplace_enabled": False,
                "user_publishing_enabled": False,
                "listing_types": [],
            },
        }
    )


@frappe.whitelist(methods=["GET"])
def get_capabilities() -> dict:
    """Feature flags for the frontend."""
    return capabilities()
