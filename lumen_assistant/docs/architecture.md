# Lumen architecture (Chat vs MCP)

## Surfaces

| Surface | Entry | Who uses it |
|---------|--------|-------------|
| **Lumen Chat** | `/copilot/`, Desk widget | Browser users with Assistant roles |
| **MCP** | `lumen_assistant.api.lumen_endpoint.handle_mcp` | Claude Desktop, Cursor, other MCP clients |

Both talk to the same Frappe site and honour Frappe permissions, but they do not
expose the same tool set.

## Tool registry split

- **MCP** builds its tool list in `api/lumen_endpoint.py`. Tools from plugins
  marked `is_chat_ui_only()` (browser tools, rich `generate_document`, etc.)
  are **always removed** for MCP callers. There is no allow path by client id.
- **Chat** uses the full registry the user is entitled to (preferences UI
  toggles plugins). Chat-only tools reach the model through Socket.IO/browser
  bridges the MCP transport cannot supply.

Skills follow the same rule via `mcp/skill_audience.py` and
`system_skills.json` (`chat_ui_only`).

## Chat engine

Turns run in `chat/engine/agent.py` → `tokens/gateway.Call` (metered) →
providers. The relay (`chat/api/chat/relay.py`) maps engine events to
Socket.IO for the SPA/widget. HITL pause state lives in **Lumen Chat Session
State** (JSON pause blob + `has_pending_interrupt`), not in MCP.

## Auth

- Chat: Frappe session cookie.
- MCP: OAuth bearer, API key/secret, or legacy token — see `api/oauth_*` and
  Lumen Settings / Frappe OAuth Settings (v16+).

## Knowledge

Installed-app behaviour is indexed into **Lumen App Knowledge Entry** rows
(`chat/engine/app_knowledge/`). Chat tools `search_app_knowledge` /
`get_doctype_logic` read that index; MCP exposes the same data tools when the
caller has rights.
