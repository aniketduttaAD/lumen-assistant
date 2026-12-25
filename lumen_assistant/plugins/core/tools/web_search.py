# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""First-party web search with domain policy.

Callers: core plugin discovery via plugins/core/plugin.py get_tools.
No existing first-party web_search tool. Reads query; returns public hits.
User instruction: Implement the plan as specified.
"""

from typing import Any, Dict

from lumen_assistant.chat.web_safety import search_web
from lumen_assistant.core.base_tool import BaseTool


class WebSearch(BaseTool):
    def __init__(self):
        super().__init__()
        self.name = "web_search"
        self.description = (
            "Search the public web for facts outside this ERPNext site. "
            "Do not use it for records that live in this database. Cite the URL."
        )
        self.inputSchema = {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Search query"}},
            "required": ["query"],
        }

    def execute(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return search_web(arguments.get("query") or "")
