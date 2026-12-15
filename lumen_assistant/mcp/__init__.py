"""
Lumen Assistant - Custom MCP Server Implementation

A streamlined MCP (Model Context Protocol) server implementation
specifically designed for Frappe Framework.

Based on the MCP specification with fixes for proper JSON serialization
and Frappe-specific optimizations.
"""

from lumen_assistant.mcp.server import MCPServer

__all__ = ["MCPServer"]
