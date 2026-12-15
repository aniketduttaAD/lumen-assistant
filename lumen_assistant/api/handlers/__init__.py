# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""MCP prompt/resource handlers (tools/initialize live in mcp/server)."""

from .prompts import handle_prompts_get, handle_prompts_list
from .resources import handle_resources_list, handle_resources_read

__all__ = [
    "handle_prompts_list",
    "handle_prompts_get",
    "handle_resources_list",
    "handle_resources_read",
]
