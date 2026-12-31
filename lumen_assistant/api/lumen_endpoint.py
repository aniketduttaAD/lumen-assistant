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

"""
MCP StreamableHTTP Endpoint

Custom MCP implementation that properly handles JSON serialization
and integrates seamlessly with Frappe's existing tool infrastructure.
"""

from typing import Optional

import frappe
from frappe import _
from frappe.utils import cint

from lumen_assistant.chat.api._rate_limits import enforce as enforce_rate_limit
from lumen_assistant.chat.api._rate_limits import ip_only
from lumen_assistant.mcp import tasks
from lumen_assistant.mcp.server import MCPServer


def _get_mcp_server_name():
    """Get MCP server name from settings or use default."""
    try:
        settings = frappe.get_single("Lumen Settings")
        return settings.mcp_server_name or "lumen-assistant"
    except Exception:
        return "lumen-assistant"


# Create MCP server instance with name from settings
mcp = MCPServer(_get_mcp_server_name())


def _mcp_limit(key: str, default: int) -> int:
    """Requests per minute; a site can raise or lower it in site_config.json."""
    return cint(frappe.conf.get(key)) or default


def _check_lumen_enabled(user: str) -> bool:
    """Check if assistant is enabled for user."""
    try:
        lumen_enabled = frappe.db.get_value("User", user, "lumen_enabled")
        if lumen_enabled is None:
            return True
        return bool(int(lumen_enabled)) if lumen_enabled else False
    except Exception:
        return True


# Only these JSON-RPC methods touch a tool, so only they need the registry built. tasks/get
# finishes a task's result with its tool, so the tasks module says which of its methods do.
_REGISTRY_METHODS = frozenset({"tools/list", "tools/call", *tasks.REGISTRY_METHODS})


def _build_tool_registry():
    """
    Build a per-request tool registry for the current user.

    Returns a fresh ``OrderedDict`` (name -> tool_dict) built on the call stack
    rather than mutating the module-level ``mcp`` instance. This keeps
    concurrent MCP requests isolated from each other: one in-flight request can
    no longer clear or overwrite the tool set another request is validating or
    executing against (issue #197). The set is also genuinely per-user, since
    ``get_available_tools`` filters by the requesting user's permissions.

    Each tool dict carries MCP annotation hints derived from its Lumen tool
    category, so MCP clients (e.g. Claude Desktop) can group tools into
    Read-only vs Write/delete instead of an undifferentiated "Other tools"
    bucket. The category is the same one shown/overridable on the Lumen admin
    page (Lumen Settings tool config tool_category) — single source of truth.

    Tools from chat-UI-only plugins are always dropped: no MCP caller gets them.
    The filter belongs here and not in the registry: the registry answers "what
    may this *user* access", which Lumen Chat's own tool-preferences UI asks over a
    session cookie, while this answers "what may an *MCP caller* see". Dropping a
    tool here also makes it uninvokable, because ``_handle_tools_call`` refuses
    any name absent from the registry it was handed — one gate, not two.

    Returns:
        OrderedDict mapping tool name to its MCP tool dict.
    """
    from collections import OrderedDict

    registry_dict = OrderedDict()
    try:
        from lumen_assistant.core.tool_registry import get_tool_registry
        from lumen_assistant.mcp.tool_adapter import build_tool_dict
        from lumen_assistant.utils.plugin_manager import get_plugin_manager
        from lumen_assistant.utils.tool_category_detector import category_to_annotations

        # Get available instances in one pass. The previous metadata -> name ->
        # get_tool loop rediscovered every external hook tool for every item.
        registry = get_tool_registry()
        available_tools = registry.get_available_tool_instances(user=frappe.session.user)

        for tool_name in get_plugin_manager().get_chat_ui_only_tools():
            available_tools.pop(tool_name, None)

        # Resolve each tool's category once (honors admin overrides stored on
        # Lumen Settings tool config; falls back to auto-detection).
        categories = _resolve_tool_categories(list(available_tools), registry, tool_instances=available_tools)

        for tool_name, tool_instance in available_tools.items():
            tool_dict = build_tool_dict(tool_instance)
            annotations = category_to_annotations(categories.get(tool_name, "read_write"))
            if annotations:
                # Merge with any annotations the tool already declared.
                tool_dict["annotations"] = {**(tool_dict.get("annotations") or {}), **annotations}
            registry_dict[tool_name] = tool_dict

        frappe.logger().info(f"Built {len(registry_dict)} enabled tools for user {frappe.session.user}")
        return registry_dict

    except Exception as e:
        frappe.log_error(title="Tool Import Error", message=f"Error importing tools: {str(e)}")
        # Never hand MCP an empty registry after a build failure — clients would
        # see "no tools" with no error. Surface the failure as a Frappe error.
        frappe.throw(
            _("Could not build the MCP tool list: {0}").format(str(e)),
            title=_("MCP Tool Registry Error"),
        )


def _resolve_tool_categories(tool_names: list, registry, tool_instances=None) -> dict:
    """
    Resolve the Lumen tool category for each tool name.

    Resolution order per tool:
      1. Stored ``Lumen Settings tool config tool_category`` (honors admin override).
      2. Auto-detected category via ``detect_tool_category`` (no config row yet).
      3. ``"read_write"`` fallback (maps to no annotation hints — safe default).

    Stored categories are batch-fetched in one query to avoid a DB read per tool.

    Args:
        tool_names: Tool names to resolve.
        registry: The tool registry (used to fetch instances for auto-detection).

    Returns:
        Dict mapping tool name -> category string.
    """
    from lumen_assistant.utils.tool_category_detector import detect_tool_category

    categories = {}

    # 1. Batch-fetch stored categories from Lumen Settings store.
    try:
        from lumen_assistant.utils import settings_store

        stored = settings_store.get_tools()
        for tool_name in tool_names:
            cat = (stored.get(tool_name) or {}).get("tool_category")
            if cat:
                categories[tool_name] = cat
    except Exception as e:
        frappe.logger().warning(f"Could not fetch tool categories: {e}")

    # 2 & 3. Fill gaps via auto-detection, defaulting to read_write.
    for tool_name in tool_names:
        if tool_name in categories:
            continue
        try:
            tool_instance = (tool_instances or {}).get(tool_name) or registry.get_tool(tool_name)
            categories[tool_name] = detect_tool_category(tool_instance) if tool_instance else "read_write"
        except Exception:
            categories[tool_name] = "read_write"

    return categories


def _requested_mcp_method() -> str | None:
    """Return the JSON-RPC method of the current request, or None if there is none.

    Parsed the way ``MCPServer.handle()`` parses it — ``force=True``, so the
    Content-Type header is ignored — because the two must never disagree. A
    client that posts without ``application/json`` is still dispatched there; a
    guard that failed to see the method would skip the per-request registry,
    leaving ``handle()`` to fall back to the empty shared one and answer
    ``tools/list`` with no tools and no error.
    """
    request = getattr(frappe.local, "request", None)
    if request is None:
        return None

    try:
        payload = request.get_json(force=True, silent=True)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    method = payload.get("method")
    return method if isinstance(method, str) else None


@mcp.register(allow_guest=False, xss_safe=True, methods=["GET", "POST", "HEAD"])
def handle_mcp():
    """
    MCP StreamableHTTP endpoint.

    Uses ERPNext's default authentication flow (allow_guest=False):
    - API Key/Secret: "Authorization: token <api_key>:<api_secret>"
    - Basic auth or active ERPNext/Frappe user session cookie

    Endpoint: /api/method/lumen_assistant.api.lumen_endpoint.handle_mcp
    Protocol: MCP StreamableHTTP, both eras: the initialize handshake (up to 2025-06-18)
    and the stateless 2026-07-28 revision (see ``mcp/protocol.py``).
    """
    from werkzeug.wrappers import Response

    # Handle HEAD request for connectivity check (ERPNext already authenticated the request)
    if frappe.request.method == "HEAD":
        response = Response()
        response.status_code = 200
        return response

    # Per-IP and per-user rate limits
    enforce_rate_limit(f"mcp-ip:{ip_only()}", _mcp_limit("lumen_mcp_ip_rate_limit", 1200), 60)
    authenticated_user = frappe.session.user
    enforce_rate_limit(f"mcp-user:{authenticated_user}", _mcp_limit("lumen_mcp_rate_limit", 600), 60)

    # Conversation this call belongs to, when the caller is Lumen Chat. Browser tools
    # read it to reach the one tab that asked; absent, they fall back to the
    # user room (every tab).
    frappe.local.lumen_session_id = frappe.request.headers.get("X-Lumen-Session-Id") or None
    # The client whose turn it is: the widget and the chat app can share a conversation, and each
    # answers only its own browser tool calls.
    frappe.local.lumen_client_type = frappe.request.headers.get("X-Lumen-Client-Type") or None

    # Callers: MCP HTTP clients via handle_mcp. Reads site_config lumen_enabled and Lumen Settings.server_enabled.
    from lumen_assistant.chat.host_gate import host_switched_off, mcp_server_enabled
    from lumen_assistant.chat.request_id import bind

    bind()
    if host_switched_off() or not mcp_server_enabled():
        frappe.throw(_("The assistant server is switched off."), frappe.PermissionError)

    # Check if user has assistant access enabled
    if not _check_lumen_enabled(authenticated_user):
        frappe.throw(
            _("Assistant access is disabled for user {0}").format(authenticated_user), frappe.PermissionError
        )

    # initialize, ping, prompts/* and resources/* never touch a tool, so they
    # skip importing and permission-checking the whole tool portfolio. Returning
    # None makes the wrapper fall through to the shared registry, which is only
    # correct for methods that never read it.
    if _requested_mcp_method() not in _REGISTRY_METHODS:
        return None

    # Build a per-request tool registry (isolated from concurrent requests) and
    # hand it back to the MCP server wrapper, which passes it into handle().
    return _build_tool_registry()
