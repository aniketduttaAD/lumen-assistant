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

"""Which skills an MCP caller may see.

Some skills describe what only Lumen can do: a chat fence only Lumen Chat renders, a Lumen Page, a tool
of the lumen plugin. Offered to Claude Desktop they spend its context on instructions it cannot
follow. They are kept to Lumen Chat the way the lumen plugin's tools are (``lumen_endpoint``): every MCP
caller is excluded, at the MCP endpoint only. Lumen's own screens read skills over a session cookie
through ``SkillManager`` and still see every one.

A skill is Chat UI only when it documents a tool a chat-UI-only plugin declares, or when its
system_skills.json entry carries ``"chat_ui_only": true``.
"""

import json
from collections.abc import Callable, Mapping
from functools import lru_cache

import frappe

from lumen_assistant.utils.plugin_manager import get_plugin_manager


@lru_cache(maxsize=1)
def flagged_skill_ids() -> frozenset[str]:
    """The system skills marked ``chat_ui_only``. The manifest changes only with the code."""
    path = frappe.get_app_path("lumen_assistant", "data", "system_skills.json")
    # nosemgrep: frappe-security-file-traversal — app-bundled skills manifest, fixed path
    with open(path) as manifest:
        return frozenset(entry["skill_id"] for entry in json.load(manifest) if entry.get("chat_ui_only"))


def visible_to_caller() -> Callable[[Mapping], bool]:
    """A test, for this request's caller, of whether a skill row (skill_id, linked_tool) is theirs to see."""
    flagged = flagged_skill_ids()
    tools = get_plugin_manager().get_declared_chat_ui_only_tools()
    return lambda skill: skill.get("skill_id") not in flagged and skill.get("linked_tool") not in tools
