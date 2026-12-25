# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""
SPA initialization endpoint.

Combines the access check, feature flags, conversation and project lists into one request.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.utils import get_system_timezone

from lumen_assistant.utils.cache import get_cached_server_settings

if TYPE_CHECKING:
    from frappe.model.document import Document


@frappe.whitelist(methods=["POST"])
def initialize_spa() -> dict:
    """
    Combined SPA initialization.

    Returns:
            dict: {
                    "access": { can_use, status, is_admin, user, mcp_endpoint_url, preferences },
                    "quota": { daily token use and limits },
                    "outstanding": None,
                    "capabilities": { features: { ... } },
                    "user_auth": { ready, site_registered, user_registered, ... },
                    "onboarding": None,
                    "sessions": [ { session_id, preview, started, last_activity }, ... ] | None (the read failed),
                    "system_timezone": str (IANA zone of every naive server datetime)
            }
    """
    from lumen_assistant.chat.api.settings.capabilities import capabilities

    user = frappe.session.user
    is_admin = "System Manager" in frappe.get_roles(user)
    access = _build_access()
    access["mcp_endpoint_url"] = get_cached_server_settings().get("mcp_endpoint_url")
    quota = _build_quota(is_admin)
    base = {
        "access": access,
        "quota": quota,
        "capabilities": capabilities(),
        "terms": {"acceptance_required": False, "can_accept": is_admin},
        "onboarding": None,
        # Key present on every path so the SPA never has to distinguish
        # "nothing owed" from "this payload predates the field".
        "outstanding": None,
        # Every naive server datetime is in this zone (spec §8.6).
        "system_timezone": get_system_timezone(),
    }
    if not access.get("can_use"):
        return {**base, "user_auth": None, "sessions": [], "projects": []}

    return {
        **base,
        "user_auth": {
            "success": True,
            "ready": True,
            "site_registered": True,
            "user_registered": True,
            "user_status": "Active",
            "memory_consent_pending": False,
            "has_mcp_servers": True,
            "active_server_count": 1,
            "servers_with_expired_tokens": 0,
            "expired_server_names": [],
            "needs_reconnect": False,
        },
        "sessions": _fetch_sessions(limit=30),
        "projects": _fetch_projects(),
        # the largest chat attachment, so the composer can say so before uploading (#33987)
        "upload_limit": _upload_limit(),
        "approval_mode": _approval_mode_state(),
        # Callers: SPA initialize_spa. Returns branding name/logo/accent. User instruction: Implement the plan as specified.
        "branding": __import__("lumen_assistant.chat.branding", fromlist=["resolve"]).resolve(),
    }


def _approval_mode_state() -> dict:
    from lumen_assistant.chat.approval_mode import state

    return state(frappe.session.user)


def _upload_limit() -> int:
    from lumen_assistant.chat.api.settings.uploads import _chat_upload_limit

    return _chat_upload_limit()


# ============================================================================
# Helper: Access check (from settings.py:can_use_lumen)
# ============================================================================


def _build_access() -> dict:
    """The single access gate, so the boot path and the standalone endpoint never diverge."""
    from lumen_assistant.chat.api.settings.access import can_use_lumen

    return can_use_lumen()


# ============================================================================
# Helper: Quota (daily token limits, engine/tokens/meter.py)
# ============================================================================


@frappe.whitelist(methods=["GET"])
def get_quota_status() -> dict:
    """Today's token use against the caller's daily limit, for the composer's meter."""
    return _build_quota("System Manager" in frappe.get_roles())


def _build_quota(is_admin: bool) -> dict:
    """Today's token use against the daily limits; a 0 limit is unlimited (-1 here)."""
    from lumen_assistant.chat.engine.tokens.meter import allowance, daily_status

    used, limit, unit = allowance(daily_status(frappe.session.user))
    return {
        "success": True,
        "plan": "Self-hosted",
        "quota_total": limit,
        "quota_used": used,
        "quota_unit": unit,
        "quota_remaining": -1 if limit == -1 else max(0, limit - used),
        "is_unlimited": limit == -1,
        "credits_exhausted": limit != -1 and used >= limit,
        "billing_enabled": False,
        "is_admin": is_admin,
        "registration_status": "Registered",
    }


# ============================================================================
# Helper: Sessions
# ============================================================================


def _fetch_sessions(limit: int = 30) -> list[dict] | None:
    """Conversation list for the SPA boot payload, or None when it could not be read.

    Delegates to the sidebar's own endpoint so the list the SPA boots with and
    the list it refetches on every ChatView remount are the same list. A private
    copy here once drifted on the ``is_archived`` filter: a page load hydrated
    the sidebar with archived conversations and the first in-app navigation
    replaced them with the filtered list, emptying the sidebar.

    A failed read must neither fail the whole boot nor pass for an empty
    account. It is logged and answered as None, which the SPA already takes as
    "not pre-fetched": it asks ``get_user_sessions`` itself.
    """
    from lumen_assistant.chat.api._helpers import _log
    from lumen_assistant.chat.api.chat.sessions import get_user_sessions

    try:
        return get_user_sessions(limit=limit)
    except Exception:
        _log("Lumen Chat boot: conversation list unavailable")
        return None


def _fetch_projects() -> list[dict] | None:
    """Project list for the SPA boot payload, or None when it could not be read.

    Delegates to the endpoint for the same reason ``_fetch_sessions`` does: a
    private copy here would drift from what the sidebar refetches.
    """
    from lumen_assistant.chat.api._helpers import _log
    from lumen_assistant.chat.api.chat.projects import get_projects

    try:
        return get_projects()
    except Exception:
        _log("Lumen Chat boot: project list unavailable")
        return None
