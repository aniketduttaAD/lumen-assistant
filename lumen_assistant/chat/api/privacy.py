# Lumen - Privacy / GDPR API
# Copyright (C) 2025-2026 Aniket Dutta
#
# Proprietary License

"""
Privacy and GDPR Data Subject Rights APIs over the local Lumen Chat DocTypes.

Everything Lumen Chat keeps about a user lives on this site: conversations, messages, projects,
preferences (including memories and profile) and the token Usage Log.
"""

import frappe
from frappe import _

from lumen_assistant.chat.home_preferences import (
    HOME_SIGNALS_CACHE_KEY,
    parse_discovery_state,
    parse_hidden_signals,
)

PREFERENCES = "Lumen Chat User Preferences"


def _truthy(value) -> bool:
    return value.lower() in ("true", "1", "yes") if isinstance(value, str) else bool(value)


def _set_pref(user: str, field: str, value) -> None:
    from lumen_assistant.chat.doctype.lumen_chat_user_preferences.lumen_chat_user_preferences import (
        LumenChatUserPreferences,
    )

    LumenChatUserPreferences.get_or_create_preferences(user).db_set(field, value)


@frappe.whitelist(methods=["GET"])
def export_my_data() -> dict:
    """
    Export all data for the current user (GDPR Article 20 — Data Portability).

    Returns structured JSON with everything Lumen Chat stores about the user on this site.
    """
    import json

    from lumen_assistant.chat.api.profile import load_profile
    from lumen_assistant.chat.engine.local import list_memories

    user = frappe.session.user

    # Append local Lumen data
    lumen_data = {
        "lumen_preferences": None,
        "lumen_messages_count": 0,
    }

    # User preferences
    prefs = frappe.db.get_value(
        "Lumen Chat User Preferences",
        {"user": user},
        [
            "widget_position",
            "widget_theme",
            "keyboard_shortcut",
            "show_suggested_prompts",
            "show_needs_you",
            "needs_you_count",
            "hidden_home_signals",
            "show_personalized_suggestions",
            "show_progress",
            "discovery_state",
        ],
        as_dict=True,
    )
    if prefs:
        lumen_data["lumen_preferences"] = {
            "widget_position": prefs.widget_position,
            "widget_theme": prefs.widget_theme,
            "keyboard_shortcut": prefs.keyboard_shortcut,
            "show_suggested_prompts": bool(prefs.show_suggested_prompts),
            "show_needs_you": bool(prefs.show_needs_you),
            "needs_you_count": prefs.needs_you_count,
            "hidden_home_signals": parse_hidden_signals(prefs.hidden_home_signals),
            "show_personalized_suggestions": bool(prefs.show_personalized_suggestions),
            "show_progress": bool(prefs.show_progress),
            "discovery_state": parse_discovery_state(prefs.discovery_state),
        }

    lumen_data["lumen_projects"] = frappe.get_all(
        "Lumen Chat Project",
        filters={"user": user},
        fields=["name", "title", "instructions", "creation"],
        order_by="creation asc",
        limit_page_length=0,
    )
    memories = list_memories(user)
    for project in lumen_data["lumen_projects"]:
        project["memory_count"] = sum(1 for m in memories if m.get("project") == project["name"])
    conversation_fields = ["name", "title", "project", "started", "last_activity", "is_archived"]
    if frappe.db.has_column("Lumen Chat Conversation", "chat_memory"):
        conversation_fields.append("chat_memory")
    lumen_data["lumen_conversations"] = [
        {
            "session_id": row.name,
            "title": row.title,
            "project": row.project,
            "started": row.started,
            "last_activity": row.last_activity,
            "is_archived": row.is_archived,
            "chat_memory": row.get("chat_memory"),
        }
        for row in frappe.get_all(
            "Lumen Chat Conversation",
            filters={"user": user},
            fields=conversation_fields,
            order_by="creation asc",
            limit_page_length=0,
        )
    ]

    lumen_data["lumen_messages"] = frappe.get_all(
        "Lumen Chat Message",
        filters={"user": user},
        fields=["session_id", "message_id", "role", "content", "model", "timestamp", "tokens_total", "cost"],
        order_by="creation asc",
        limit_page_length=0,
    )
    lumen_data["lumen_messages_count"] = len(lumen_data["lumen_messages"])
    lumen_data["lumen_memories"] = memories
    lumen_data["lumen_profile"] = load_profile(user)
    lumen_data["lumen_usage_log"] = frappe.get_all(
        "Lumen Chat Usage Log",
        filters={"user": user},
        fields=["timestamp", "session_id", "model", "purpose", "tokens_total", "cost"],
        order_by="timestamp asc",
        limit_page_length=0,
    )
    return {"status": "success", "data": {"lumen": json.loads(frappe.as_json(lumen_data))}}


@frappe.whitelist(methods=["POST"])
def erase_my_data(password: str | None = None) -> dict:
    """
    Delete all data for the current user (GDPR Article 17 — Right to Erasure).

    Requires password confirmation for safety. Deletes the user's Lumen Chat messages,
    conversations, projects, preferences (with memories and profile), session state,
    token usage rows, attached chat files and OAuth tokens.
    """
    user = frappe.session.user

    # Require password confirmation for destructive operation
    if not password:
        frappe.throw(_("Password confirmation is required to delete all data"))

    from frappe.utils.password import check_password

    try:
        check_password(user, password)
    except frappe.AuthenticationError:
        frappe.throw(_("Incorrect password"))

    # 2. Collect Lumen Message names BEFORE deleting so we can cascade
    #    into attached File docs (Lumen-H10 — incomplete GDPR erasure).
    message_names = frappe.get_all(
        "Lumen Chat Message",
        filters={"user": user},
        pluck="name",
        limit_page_length=0,
    )
    file_names: list[str] = []
    if message_names:
        file_names = frappe.get_all(
            "File",
            filters={
                "attached_to_doctype": "Lumen Chat Message",
                "attached_to_name": ["in", message_names],
            },
            pluck="name",
            limit_page_length=0,
        )

    # 3. Delete user-keyed rows. Use ``frappe.db.delete`` for bulk
    #    integrity — these DocTypes have no on_trash side effects we
    #    need to fire, and this avoids N document loads.
    local_deleted = len(message_names)
    frappe.db.delete("Lumen Chat Message", {"user": user})
    frappe.db.delete("Lumen Chat Conversation", {"user": user})
    frappe.db.delete("Lumen Chat Project", {"user": user})
    session_ids = frappe.get_all("Lumen Chat Session State", filters={"user": user}, pluck="name")
    if session_ids:
        frappe.db.delete("Lumen Chat Session State", {"name": ["in", session_ids]})

    prefs_name = frappe.db.get_value("Lumen Chat User Preferences", {"user": user}, "name")
    frappe.db.delete("Lumen Chat User Preferences", {"user": user})
    # db.delete skips the controller's on_update, which is what drops the cached home payload.
    frappe.cache.hdel(HOME_SIGNALS_CACHE_KEY, user)

    # Lumen Usage Log — ships with the app; safe no-op if table absent.
    usage_log_deleted = 0
    try:
        usage_log_deleted = frappe.db.count("Lumen Chat Usage Log", {"user": user})
        frappe.db.delete("Lumen Chat Usage Log", {"user": user})
    except Exception as e:
        frappe.log_error(
            title="Lumen GDPR Erasure", message=f"Lumen Chat Usage Log cleanup skipped for {user}: {e}"
        )

    # OAuth Bearer Token — invalidates any mobile / SDK session still
    # using the user's tokens. Compatibility note: active mobile
    # sessions will need to re-authenticate after erasure.
    oauth_deleted = 0
    try:
        oauth_deleted = frappe.db.count("OAuth Bearer Token", {"user": user})
        frappe.db.delete("OAuth Bearer Token", {"user": user})
    except Exception as e:
        frappe.log_error(
            title="Lumen GDPR Erasure", message=f"OAuth Bearer Token cleanup failed for {user}: {e}"
        )

    # 4. Delete File docs through the ORM so the on_trash hook wipes
    #    the backing bytes from disk. Bulk db.delete would leave files
    #    orphaned on the filesystem. A chat file the user attached to a
    #    business document (attach_chat_file) keeps its bytes: that copy
    #    is a File of the document, not of the chat, and shares the content.
    files_deleted = 0
    for fname in file_names:
        try:
            frappe.delete_doc("File", fname, force=True, ignore_permissions=True)
            files_deleted += 1
        except Exception as e:
            frappe.log_error(
                title="Lumen GDPR Erasure", message=f"Failed to delete File {fname} during erasure: {e}"
            )

    # 5. Audit trail — one summary entry the DPO can grep for.
    frappe.log_error(
        title="Lumen GDPR Erasure",
        message=(
            f"Erased Lumen data for {user}: "
            f"messages={local_deleted}, files={files_deleted}, "
            f"usage_log={usage_log_deleted}, oauth_tokens={oauth_deleted}, "
            f"preferences={1 if prefs_name else 0}"
        ),
    )

    result = {"deleted": {}}
    result["deleted"]["lumen_messages"] = local_deleted
    result["deleted"]["lumen_preferences"] = 1 if prefs_name else 0
    result["deleted"]["lumen_usage_log"] = usage_log_deleted
    result["deleted"]["lumen_oauth_tokens"] = oauth_deleted
    result["deleted"]["lumen_attached_files"] = files_deleted
    result["status"] = "success"

    return result


@frappe.whitelist(methods=["POST"])
def update_my_data(updates: str | None = None) -> dict:
    """
    Update personal data for the current user (GDPR Article 16 — Rectification).

    Updatable fields: display_name, email, timezone, locale, custom_instructions.
    """
    import json

    from lumen_assistant.chat.api.profile import update_profile

    updates_dict = json.loads(updates) if isinstance(updates, str) else updates
    if not updates_dict:
        frappe.throw(_("No updates provided"))
    if "email" in updates_dict:
        frappe.throw(_("Change your email from your Frappe user settings."))
    return update_profile(
        **{
            k: v
            for k, v in updates_dict.items()
            if k in ("display_name", "timezone", "locale", "custom_instructions")
        }
    )


@frappe.whitelist(methods=["POST"])
def restrict_my_processing(restrict: bool = True) -> dict:
    """
    Restrict or unrestrict data processing (GDPR Article 18).

    While restricted, chat still answers and usage is still metered, but no new messages or
    attachments are saved to the chat history, memories are neither read nor written, no live-turn
    snapshot or session state is kept, and turns never run as queued jobs.
    """
    restrict = _truthy(restrict)
    _set_pref(frappe.session.user, "processing_restricted", 1 if restrict else 0)
    return {"success": True, "processing_restricted": restrict}


def _set_processing_restricted_flag(user: str, restricted: bool) -> None:
    """Write the local mirror of Lumen Chat's processing_restricted flag."""
    if not frappe.db.exists("Lumen Chat User Preferences", user):
        prefs = frappe.get_doc(
            {
                "doctype": "Lumen Chat User Preferences",
                "user": user,
                "processing_restricted": 1 if restricted else 0,
            }
        )
        prefs.insert(ignore_permissions=True)
    else:
        frappe.db.set_value(
            "Lumen Chat User Preferences",
            user,
            "processing_restricted",
            1 if restricted else 0,
        )


@frappe.whitelist(methods=["POST"])
def update_my_consent(consent_type: str | None = None, granted: bool = True) -> dict:
    """
    Update consent for a specific processing activity.

    Args:
            consent_type: Type of consent (e.g., "memory")
            granted: True to grant, False to withdraw
    """
    if consent_type != "memory":
        frappe.throw(_("Unknown consent type"))
    granted = _truthy(granted)
    _set_pref(frappe.session.user, "memory_consent", 1 if granted else 0)
    return {"success": True, "consent_type": consent_type, "granted": granted}


@frappe.whitelist(methods=["POST"])
def confirm_memory_consent(keep: bool = False) -> dict:
    """Keep memory on, or turn it off and delete the user's memories."""
    from lumen_assistant.chat.engine.local import delete_memories

    keep = _truthy(keep)
    _set_pref(frappe.session.user, "memory_consent", 1 if keep else 0)
    if not keep:
        delete_memories(frappe.session.user)
    return {"memory_consent": keep}


_CONSENT_POLICIES = ("Opt-In", "Opt-Out")


def _consent_policy(tenant_config: dict | None) -> str | None:
    """The workspace's memory-consent policy, or None when Lumen Chat states no known one."""
    if not isinstance(tenant_config, dict):
        return None
    policy = tenant_config.get("default_memory_consent")
    return policy if policy in _CONSENT_POLICIES else None


@frappe.whitelist(methods=["GET"])
def get_privacy_config() -> dict:
    """The site's memory-consent policy and the current user's privacy state."""
    user = frappe.session.user
    is_admin = "System Manager" in frappe.get_roles(user)
    tenant = {
        "default_memory_consent": "Opt-Out",
        "conversation_retention_days": None,
        "privacy_contact_email": None,
    }
    prefs = (
        frappe.db.get_value(PREFERENCES, user, ["memory_consent", "processing_restricted"], as_dict=True)
        or {}
    )
    result = {
        "is_admin": is_admin,
        "default_memory_consent": tenant["default_memory_consent"],
        "user_privacy": {
            "memory_consent": bool(prefs.get("memory_consent", 1)),
            "memory_consent_pending": False,
            "processing_restricted": bool(prefs.get("processing_restricted")),
        },
    }
    if is_admin:
        result["tenant"] = tenant
    return result


@frappe.whitelist(methods=["POST"])
def update_privacy_config(config: str | None = None) -> dict:
    """Site privacy settings are fixed on a self-hosted install: memory is opt-out and saved only
    when a user asks the assistant to remember something."""
    frappe.only_for("System Manager")
    frappe.throw(_("Privacy settings are fixed on this site."))


@frappe.whitelist(methods=["POST"])
def save_initial_consent(memory_consent: bool = False) -> dict:
    """Save the onboarding consent choice and mark the privacy tour complete."""
    memory_consent = _truthy(memory_consent)
    _set_pref(frappe.session.user, "memory_consent", 1 if memory_consent else 0)
    _set_pref(frappe.session.user, "privacy_consent_complete", 1)
    return {"success": True, "memory_consent": memory_consent}
