# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import hashlib
import os

from . import __version__ as app_version

app_name = "lumen_assistant"
app_title = "Lumen Assistant"
app_publisher = "Aniket Dutta"
app_description = "AI Assistant with MCP and Lumen Chat for the Frappe framework"
app_logo_url = "/assets/lumen_assistant/images/lumen-icon.png"
website_context = {
    "favicon": "/assets/lumen_assistant/images/lumen-animated.svg",
    "splash_image": "/assets/lumen_assistant/images/lumen-animated.svg",
}
app_email = "aniketdutta318@gmail.com"
app_license = "AGPL-3.0-or-later"
app_version = app_version

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/lumen_assistant/css/lumen_assistant.css"
# app_include_js = "/assets/lumen_assistant/js/lumen_assistant.js"

# include js, css files in header of web template
# web_include_css = "/assets/lumen_assistant/css/lumen_assistant.css"
# web_include_js = "/assets/lumen_assistant/js/lumen_assistant.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "lumen_assistant/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# "Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jenv = {
    "methods": [
    ]
}

# Installation
# ------------

after_install = [
    "lumen_assistant.utils.migration_hooks.after_install",
    "lumen_assistant.utils.email_invite.send_lumen_admin_invite",
]


# Uninstallation
# ------------

# before_uninstall = "lumen_assistant.uninstall.before_uninstall"
after_uninstall = "lumen_assistant.utils.migration_hooks.after_uninstall"

# Fired before ANY app is uninstalled (including other apps). Used to clean up
# Lumen skill rows registered by that app via its assistant_skills hook.
before_app_uninstall = "lumen_assistant.utils.migration_hooks.before_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "lumen_assistant.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
    "Lumen Audit Log": "lumen_assistant.utils.permissions.get_audit_permission_query_conditions",
    "Lumen Page": ("lumen_assistant.lumen.doctype.lumen_page.lumen_page.get_permission_query_conditions"),
}

# has_permission = {
# "Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# "ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
    "Lumen Settings": {"on_update": "lumen_assistant.utils.cache.invalidate_settings_cache"},
}

# App knowledge index (chat/engine/app_knowledge): a customisation record saved or deleted in Desk
# updates its own row, so the assistant sees it without waiting for the daily rebuild.
_INDEX_RECORD = "lumen_assistant.chat.engine.app_knowledge.indexer.index_site_record"
for _doctype in (
    "Page",
    "Web Page",
    "Web Template",
    "Workspace",
    "Custom HTML Block",
    "Report",
    "Print Format",
    "Server Script",
    "Client Script",
    "Lumen Page",
    "Lumen Knowledge",
    "Custom Field",
    "Property Setter",
    "Workflow",
    "DocType",
    "Notification",
    "Web Form",
    "Dashboard",
    "Dashboard Chart",
    "Number Card",
    "Letter Head",
    "Assignment Rule",
    "Webhook",
    "Email Template",
    "Auto Email Report",
    "Scheduled Job Type",
    "Auto Repeat",
):
    doc_events.setdefault(_doctype, {}).update({"on_update": _INDEX_RECORD, "on_trash": _INDEX_RECORD})

# Scheduled Tasks
# ---------------

scheduler_events = {
    "cron": {
        "0 0 * * *": [
            "lumen_assistant.lumen.server.cleanup_old_logs",
            # old-ID rows whose record was deleted by hand since (#34244)
            "lumen_assistant.utils.import_keys.sweep_orphans",
            # MCP task rows past their 24 h TTL (spec §7.4)
            "lumen_assistant.mcp.tasks.delete_expired",
        ],
        "*/30 * * * *": ["lumen_assistant.utils.cache.warm_cache"],
        # a migration plan whose worker died is Running for ever: end it (#34431)
        "*/10 * * * *": ["lumen_assistant.utils.import_plan.sweep_dead_plans"],
    },
    # Callers: Frappe scheduler. Expires Lumen Proposed Change rows.
    "hourly": ["lumen_assistant.chat.customisation_queue.expire_proposals"],
}

# Testing
# -------

# before_tests = "lumen_assistant.install.before_tests"

# Overriding Methods
# ------------------------------
#
# Override Frappe's OAuth endpoints
# - openid_configuration: Add MCP-required fields
# - get_token: Properly handle Basic auth for client authentication
override_whitelisted_methods = {
    "frappe.integrations.oauth2.openid_configuration": "lumen_assistant.api.oauth_discovery.openid_configuration",
    "frappe.integrations.oauth2.get_token": "lumen_assistant.api.oauth_token.get_token",
}

# Custom Page Renderers
# ----------------------

# Handle .well-known OAuth endpoints with custom renderer, and serve Lumen Chat's
# service worker at /lumen/sw.js (in scope for the SPA; see chat/service_worker.py)
page_renderer = [
    "lumen_assistant.api.oauth_wellknown_renderer.WellKnownRenderer",
    "lumen_assistant.chat.service_worker.LumenChatServiceWorker",
]

#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# "Task": "lumen_assistant.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# A record an import made (a customer, an item) can be deleted although the import key map
# still names it: the map never blocks that, and a row whose record is gone stops resolving (#34244).
ignore_links_on_delete = ["Lumen Import Key Map"]


# User Data Protection
# --------------------

# user_data_fields = [
# {
# "doctype": "{doctype_1}",
# "filter_by": "{filter_by}",
# "redact_fields": ["{field_1}", "{field_2}"],
# "partial": 1,
# },
# {
# "doctype": "{doctype_2}",
# "filter_by": "{filter_by}",
# "partial": 1,
# },
# {
# "doctype": "{doctype_3}",
# "strict": False,
# },
# {
# "doctype": "{doctype_4}"
# }
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# "lumen_assistant.auth.validate"
# ]

# Request Hooks
# -------------

# Handle CORS for OAuth endpoints (dynamic client registration, token endpoints, etc.)
# Sets frappe.conf.allow_cors (V15) and frappe.local.allow_cors (V16+) based on
# "Allowed Public Client Origins" setting - works immediately without restart
before_request = ["lumen_assistant.api.oauth_cors.set_cors_for_oauth_endpoints"]

# Automatically update python controller files with type annotations for DocTypes
# Use Developer Mode in Bench set up to auto append type annotation
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# "Logging DocType Name": 30  # days to retain logs
# }

# Standard Roles
# ---------------

standard_roles = [
    {"role": "Lumen User", "role_color": "#3498db"},
    {"role": "Lumen Admin", "role_color": "#e74c3c"},
]

# Boot
# -----

# boot_session = "lumen_assistant.boot.boot_session"

# Startup
# -------

app_startup = "lumen_assistant.startup.startup"
before_migrate = "lumen_assistant.utils.migration_hooks.before_migrate"
after_migrate = [
    "lumen_assistant.startup.startup",
    "lumen_assistant.utils.migration_hooks.after_migrate",
    # The widget's route list is cached without expiry; an upgrade can change which apps are supported.
    "lumen_assistant.chat.embed.apps.clear_routes_cache",
]

# Fixtures
# --------

fixtures = [
    {"doctype": "Custom Field", "filters": {"dt": "User", "fieldname": ["in", ["lumen_enabled"]]}},
    {
        "doctype": "Custom Field",
        "filters": {"dt": "File", "fieldname": ["in", ["lumen_pending_chat_attachment"]]},
    },
    {"doctype": "Role", "filters": {"role_name": ["in", ["Lumen User", "Lumen Admin"]]}},
    # System prompt templates - these are installed via after_migrate hook
    # because they require special handling for child table data (arguments)
]

# Enhanced Plugin Architecture
# ----------------------------

# Tool discovery from external apps via hooks
assistant_tools = [
    # Core tools are discovered automatically from plugins
]

# Tool configuration overrides
assistant_tool_configs = {
    # Example tool config:
    # "document_create": {
    #     "max_batch_size": 100,
    #     "timeout": 30
    # }
}


# --- Lumen Chat: unconditional registration with runtime gates ---
#
# All chat hooks below are registered at every worker boot regardless of the
# `Lumen Settings.enable_lumen_chat` toggle. Each consumer checks the
# gate at request time via `lumen_assistant.chat.gate.is_chat_enabled()`:
#
#   - Widget JS: the launcher mounts nothing when the gate is off
#   - SPA `/lumen` controller: returns 404 when off
#   - `add_to_apps_screen`: `has_permission` (can_use_lumen) returns False
#   - `doc_events` dispatcher: early-returns when off
#   - `scheduler_events`: handlers early-return when off
#   - Permission hooks: cheap to keep registered; only invoked when querying
#     chat DocTypes, which doesn't happen meaningfully when chat is off
#
# This eliminates the boot-time gate entirely so toggling Lumen Chat from the
# admin UI takes effect immediately across all workers without `bench restart`.

# Widget assets ship unhashed and Frappe serves /assets with `max-age=43200`, so
# a browser keeps running the previous widget for up to 12h after a deploy. That
# silently splits client and server across a release — the browser-tool progress
# protocol was the first contract where an old cached widget actively broke the
# new server.
#
# The app version busts the cache across RELEASES, but semantic-release owns it
# (.releaserc rewrites __init__.py), so it never moves within one — which is
# every dev rebuild and every manual same-version deploy. A short digest of the
# widget sources covers that gap: it changes when and only when the files do,
# and unlike an mtime it agrees across workers and machines.
_WIDGET_ASSET_DIR = os.path.join(os.path.dirname(__file__), "public", "chat", "widget")


def _widget_asset_revision(directory: str = None) -> str:
    """Short digest of the widget sources, or "" when they cannot be read.

    Vendor bundles under libs/ are excluded — they are pinned and move with
    releases. A stale stamp is a caching problem; raising here is an outage,
    so every failure degrades to the release version alone.
    """
    directory = directory or _WIDGET_ASSET_DIR
    try:
        digest = hashlib.sha1()
        for name in sorted(os.listdir(directory)):
            if not name.endswith((".js", ".css")):
                continue
            # `directory` is a module-relative constant and `name` comes from
            # os.listdir of it, filtered to .js/.css — no request data here.
            path = os.path.join(directory, name)
            with open(path, "rb") as handle:  # nosemgrep: frappe-security-file-traversal
                digest.update(handle.read())
        return digest.hexdigest()[:10]
    except Exception:
        return ""


_WIDGET_ASSET_REVISION = _widget_asset_revision()
_WIDGET_ASSET_VERSION = f"{app_version}-{_WIDGET_ASSET_REVISION}" if _WIDGET_ASSET_REVISION else app_version


def _widget_asset(path: str) -> str:
    return f"{path}?v={_WIDGET_ASSET_VERSION}"


# The widget ships its own stylesheet inside its Shadow DOM, so the Desk
# loads no widget CSS.
app_include_css = [
    "/assets/lumen_assistant/css/lumen_desk.css",
]

# The widget itself is a hashed Vite build; `widget_loader.js` imports it from
# the entry that `extend_bootinfo` reads out of the build manifest.
extend_bootinfo = ["lumen_assistant.chat.widget_boot.extend_bootinfo"]

# Standalone Frappe apps (Helpdesk, Insights…) render their own HTML, which app_include_js never
# reaches. The hook adds the widget loader to apps an admin enabled; see chat/embed/inject.py.
after_request = ["lumen_assistant.chat.embed.inject.inject_widget"]

app_include_js = [
    # Diagnostics first: it records console and network from the moment it
    # loads, and a Desk boot error is exactly the one users complain about.
    # Depends only on the redact helper loaded with it, so it cannot fail to load.
    _widget_asset("/assets/lumen_assistant/chat/widget/widget_diagnostics_redact.js"),
    _widget_asset("/assets/lumen_assistant/chat/widget/widget_diagnostics_recorder.js"),
    _widget_asset("/assets/lumen_assistant/chat/widget/widget_loader.js"),
]

# SPA route — always registered. `www/lumen.py` returns 404 when the gate
# is off so the route exists but is inert.
website_route_rules = [
    {"from_route": "/lumen/<path:app_path>", "to_route": "lumen"},
]

# Apps-screen entry. `can_use_lumen` enforces the chat gate at request time.
add_to_apps_screen = [
    {
        "name": "Lumen",
        "logo": "/assets/lumen_assistant/images/lumen-icon.png",
        "title": "Lumen",
        "route": "/desk/lumen-settings",
        "has_permission": "lumen_assistant.chat.api.settings.access.can_use_lumen",
    }
]

# Seed Lumen Chat Settings defaults on fresh install.
after_install.append("lumen_assistant.chat.hooks.install.after_install")

# App knowledge index: after migrate, index migrated apps (or custom apps) incrementally; site
# records upsert without a full wipe. Manual refetch: Lumen Chat Settings → Refetch Custom Apps.
after_migrate.append("lumen_assistant.chat.engine.app_knowledge.indexer.enqueue_after_migrate")
# A personal data deletion only redacts text: an import session's files go with it too (#34539).
# on_change, not on_update: Frappe ends the request with db_set("status", "Deleted"), which runs
# on_change only (on_change also runs after every save).
doc_events.setdefault("Personal Data Deletion Request", {})["on_change"] = (
    "lumen_assistant.utils.import_retention.purge_user_sessions"
)

# Permission filters for chat DocTypes — registered unconditionally; only
# fires when someone queries these tables, which is itself a chat-on activity.
permission_query_conditions.update(
    {
        "Lumen Chat Message": (
            "lumen_assistant.chat.utils.permissions.get_lumen_message_permission_query_conditions"
        ),
        "Lumen Chat Usage Log": (
            "lumen_assistant.chat.utils.permissions.get_lumen_usage_log_permission_query_conditions"
        ),
        "Lumen Chat User Preferences": (
            "lumen_assistant.chat.utils.permissions.get_lumen_user_preferences_permission_query_conditions"
        ),
        "Lumen Chat Conversation": (
            "lumen_assistant.chat.utils.permissions.get_lumen_conversation_permission_query_conditions"
        ),
        "Lumen Chat Project": (
            "lumen_assistant.chat.utils.permissions.get_lumen_project_permission_query_conditions"
        ),
        # Zero-retention session blob: scoped to owner only (no System Manager
        # role exemption — only literal Administrator) to close the All-role IDOR.
        "Lumen Chat Session State": (
            "lumen_assistant.chat.doctype.lumen_chat_session_state"
            ".lumen_chat_session_state.get_permission_query_conditions"
        ),
        # Import sessions follow Lumen Chat Message: their user, and System Managers.
        "Lumen Import Session": (
            "lumen_assistant.lumen.doctype.lumen_import_session"
            ".lumen_import_session.get_permission_query_conditions"
        ),
    }
)

has_permission = {
    "Lumen Chat Message": ("lumen_assistant.chat.utils.permissions.has_lumen_message_permission"),
    "Lumen Chat Usage Log": ("lumen_assistant.chat.utils.permissions.has_lumen_usage_log_permission"),
    "Lumen Chat User Preferences": (
        "lumen_assistant.chat.utils.permissions.has_lumen_user_preferences_permission"
    ),
    "Lumen Chat Conversation": ("lumen_assistant.chat.utils.permissions.has_lumen_conversation_permission"),
    "Lumen Chat Project": ("lumen_assistant.chat.utils.permissions.has_lumen_project_permission"),
    "Lumen Chat Session State": (
        "lumen_assistant.chat.doctype.lumen_chat_session_state.lumen_chat_session_state.has_permission"
    ),
    "Lumen Import Session": (
        "lumen_assistant.lumen.doctype.lumen_import_session.lumen_import_session.has_permission"
    ),
    # A personal page opens only for its owner; System Managers act on any page.
    "Lumen Page": "lumen_assistant.lumen.doctype.lumen_page.lumen_page.has_permission",
}

# Scheduled jobs — each handler early-returns when chat is off.
scheduler_events.setdefault("daily", [])
scheduler_events["daily"].extend(
    [
        "lumen_assistant.chat.scheduler.retention.cleanup_old_messages",
        "lumen_assistant.utils.import_retention.purge_old_sessions",
        "lumen_assistant.chat.scheduler.attachment_sweep.sweep_orphan_chat_attachments",
        # catches custom code edited outside a migrate (Server Scripts, Client Scripts, Web Pages)
        "lumen_assistant.chat.engine.app_knowledge.indexer.enqueue_rebuild",
    ]
)

default_log_clearing_doctypes = {
    "Error Log": 30,
}

user_data_fields = [
    {"doctype": "Lumen Chat Message", "filter_by": "user", "strict": False},
    {"doctype": "Lumen Chat User Preferences", "filter_by": "user", "strict": False},
    {"doctype": "Lumen Chat Usage Log", "filter_by": "user", "strict": False},
    {"doctype": "Lumen Import Session", "filter_by": "user", "strict": False},
    {"doctype": "Lumen Chat Conversation", "filter_by": "user", "strict": False},
    {"doctype": "Lumen Chat Project", "filter_by": "user", "strict": False},
]

# NOTE: Lumen browser and document tools are discovered via the `plugins/lumen/`
# plugin directory (see `plugins/lumen/plugin.py`). They must NOT be re-listed
# in `assistant_tools` — that hook is for external apps to inject tools into
# the "custom_tools" plugin slot, and listing them here would cause the same
# tools to be registered twice with the wrong `plugin_name` (the hook copy
# overwrites the directory copy, mislabelling Lumen tools as "custom_tools").

# A file's extracted text goes with the file.
doc_events.setdefault("File", {})["on_trash"] = (
    "lumen_assistant.chat.doctype.lumen_file_text.lumen_file_text.remove_for_file"
)
