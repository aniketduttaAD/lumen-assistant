# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Session auth status and the signed-in user's details. All local to this site."""

import frappe
from frappe import _

from lumen_assistant.chat.gate import is_chat_enabled


# OAuth callback must accept guest requests by definition; returns a static
# 200 with no state side effects, so it cannot leak anything.
@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep: guest-whitelisted-method
def oauth_callback() -> dict:
    """Placeholder OAuth callback endpoint, required by the OAuth Client doctype."""
    return {"status": "ok"}


@frappe.whitelist(methods=["GET"])
def get_user_auth_status() -> dict:
    """Whether the session user can chat. The engine runs in this site, so a logged-in user is ready."""
    ready = frappe.session.user != "Guest" and is_chat_enabled()
    return {
        "success": True,
        "ready": ready,
        "site_registered": True,
        "user_registered": ready,
        "has_mcp_servers": True,
        "active_server_count": 1,
        "servers_with_expired_tokens": 0,
        "needs_reconnect": False,
    }


@frappe.whitelist(methods=["GET"])
def get_user_info() -> dict:
    """
    Get the signed-in user's profile details.

    Returns:
            dict: {
                    "name": str (user id/email),
                    "email": str,
                    "full_name": str,
                    "user_image": str (URL),
                    "roles": list
            }
    """
    user = frappe.session.user

    if user == "Guest":
        frappe.throw(_("Not authenticated"), frappe.AuthenticationError)

    user_doc = frappe.get_doc("User", user)
    roles = frappe.get_roles(user)

    return {
        "name": user,
        "email": user_doc.email or user,
        "full_name": user_doc.full_name or user,
        "user_image": user_doc.user_image,
        "roles": roles,
    }
