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
Lumen Plugin for Lumen Assistant.

Provides tools migrated from an earlier copilot package:
  - send_email: queues email via the site's Email Account
  - generate_document: renders rich-block content to HTML/PDF documents
  - attach_chat_file: attaches a file the user uploaded in chat to a document
  - browser_get_form_data: read form field values from the current page
  - browser_get_page_context: get structured info about the current page
  - browser_capture_diagnostics: collect console + network errors + screenshot
  - browser_navigate_to: navigate the user's browser to a Frappe route
  - browser_take_screenshot: capture a screenshot of the current page
  - browser_wait_for_page: wait for the page to finish loading
  - list_insights_dashboards, get_insights_dashboard, get_insights_chart: read Frappe
    Insights v3 dashboards and charts with their numbers, as the user (only on a site
    with Insights installed; see insights/tool.py)

Utility modules (not registered as tools):
  - rich_blocks: helper imported by generate_document
  - base_browser_tool: base class for all browser tools
  - browser_bridge: Socket.IO + Redis bridge for browser tool communication
"""

from typing import Any, Dict, List, Optional, Tuple

from lumen_assistant.core.tool_packs import ToolPack
from lumen_assistant.plugins.base_plugin import BasePlugin


class LumenPlugin(BasePlugin):
    """
    Plugin bundling tools originally shipped in an earlier copilot package.

    The chat UI itself lives in lumen_assistant/chat/ and is gated
    by Lumen Settings.enable_lumen_chat.

    These tools are Chat UI only. Each of them needs something no MCP
    client can supply: the browser tools run inside the Lumen Chat page over
    Socket.IO, and generate_document renders through Lumen Chat's rich-block
    renderer. Offered to Claude Desktop, a browser tool would publish a
    realtime request nobody is listening for and fail only after the 30 second
    timeout, so they are excluded from the MCP endpoint for every caller —
    see ``is_chat_ui_only``. send_email carried no such dependency and now
    lives in the core plugin, where every client can still use it.
    """

    def get_info(self) -> Dict[str, Any]:
        return {
            "name": "lumen",
            "display_name": "Lumen Tools",
            "description": (
                "Document generation, browser automation and Frappe Insights reading for Lumen Chat. "
                "These tools run inside the Lumen Chat page, so they are "
                "Chat UI only: they are excluded from the MCP endpoint, so MCP "
                "clients such as Claude Desktop never see them."
            ),
            "version": "1.0.0",
            "author": "Aniket Dutta",
            "dependencies": [],
            "requires_restart": False,
        }

    def get_tools(self) -> List[str]:
        # Tools migrated from an earlier copilot package.
        # base_browser_tool, browser_bridge, and rich_blocks are utility modules
        # imported by tools above; they are NOT themselves tools.
        return [
            "generate_document",
            "attach_chat_file",
            "browser_get_form_data",
            "browser_get_page_context",
            "browser_capture_diagnostics",
            "browser_navigate_to",
            "browser_take_screenshot",
            "browser_wait_for_page",
            # What the widget reads on an Insights page. Skipped where Insights is not installed.
            "list_insights_dashboards",
            "get_insights_dashboard",
            "get_insights_chart",
            # Replies on a Helpdesk ticket through Helpdesk's own flow. Skipped where Helpdesk is not installed.
            "reply_to_helpdesk_ticket",
            # Follow up on Frappe CRM leads and deals through CRM's own flows. Skipped without CRM.
            "get_crm_activity",
            "send_crm_email",
            "convert_crm_lead",
            "add_crm_activity",
        ]

    def get_tool_packs(self) -> List[ToolPack]:
        # screenshot_vision has no registered tool on this branch, so it is not listed.
        # generate_document and attach_chat_file stay in the base set.
        return [
            ToolPack(
                id="crm",
                title="Frappe CRM",
                description="Working with Frappe CRM leads and deals: their activity, emailing a lead, converting a lead to a deal",
                tools=("add_crm_activity", "convert_crm_lead", "get_crm_activity", "send_crm_email"),
            ),
            ToolPack(
                id="helpdesk",
                title="Helpdesk",
                description="Replying to a customer on a Helpdesk ticket",
                tools=("reply_to_helpdesk_ticket",),
            ),
            ToolPack(
                id="insights",
                title="Frappe Insights",
                description="Reading reports built in the Frappe Insights app: its dashboards, charts and their numbers",
                tools=("get_insights_chart", "get_insights_dashboard", "list_insights_dashboards"),
            ),
            ToolPack(
                id="browser",
                title="Browser",
                description="Reading or acting on the page the user has open in their browser: the current form, a screenshot, navigating",
                tools=(
                    "browser_capture_diagnostics",
                    "browser_get_form_data",
                    "browser_get_page_context",
                    "browser_navigate_to",
                    "browser_take_screenshot",
                    "browser_wait_for_page",
                ),
            ),
        ]

    def is_chat_ui_only(self) -> bool:
        return True

    def validate_environment(self) -> Tuple[bool, Optional[str]]:
        # No environment dependencies for these tools.
        return True, None
