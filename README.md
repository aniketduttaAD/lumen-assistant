# Lumen Assistant

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="lumen_assistant/assets/svg/lumen-lockup-animated-dark.svg">
  <img src="lumen_assistant/assets/svg/lumen-lockup-animated-light.svg" alt="Lumen" width="280">
</picture>

> Talk to your ERPNext site. Lumen is a self-hosted Frappe app. Lumen Chat lives at `/lumen` and in the Desk widget. External clients connect through the Lumen MCP endpoint.

[![License](https://img.shields.io/badge/license-AGPL--3.0--or--later-green)](LICENSE)
[![MCP](https://img.shields.io/badge/MCP-2025--06--18-orange)](https://modelcontextprotocol.io)
[![Version](https://img.shields.io/badge/version-1.0.0-blue)](lumen_assistant/change_log/v1/v1_0_0.md)

**Publisher:** Aniket Dutta · **License:** AGPL-3.0-or-later · **Source:** https://github.com/aniketduttaAD/lumen-assistant

The product mark is the animated indigo modules icon with a cyan orb. Lumen Chat uses that SVG mark for branding and for AI reply avatars. The Frappe apps-screen logo stays a square PNG.

---

## What you get

| Door | Who uses it | LLM | Auth |
|------|-------------|-----|------|
| **Lumen Chat** | People on your site (`/lumen`, Desk widget) | Gemini or OpenRouter (admin key) | Logged-in Frappe user |
| **MCP endpoint** | Claude Desktop, ChatGPT, Cursor, and other MCP clients | The client's model | OAuth 2.0 / API key as that ERPNext user |

Both doors share the same plugins, tools, skills, and permissions. Tool calls run as the signed-in user. Chat usage is metered per message. MCP calls land in **Lumen Audit Log**.

Ask things like overdue invoices, workflow approvals, "why does this field hide?", or "what does our custom app do on submit?" Answers can cite `path:line` from the MariaDB app-knowledge index.

### Features

- Lumen Chat SPA at `/lumen`, with conversations, projects, memory, and file upload
- Desk widget with browser tools on the open tab
- Lumen Pages: personal or shared HTML pages beside chat
- MCP StreamableHTTP server for Claude, ChatGPT, Cursor, and other clients
- OAuth 2.0 with PKCE, API key auth, and protected-resource discovery
- Document CRUD, search, reports, workflows, and email, inside Frappe permissions
- Custom-app knowledge: controllers, hooks, Script Reports, Custom Fields, workflows
- Skills and prompt templates stored on the site
- Human approval for deletes, outbound mail, and unscoped writes
- Read-only ceilings for chat and MCP
- Token tiers FAST / WORK / DEEP, usage log, and cost chips
- Optional voice transcription and local OCR extras
- Lumen Settings and Lumen Chat Settings for plugins, tools, skills, branding, and provider keys

---

## MCP endpoint

This is the endpoint MCP clients connect to:

```
https://<your-site>/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp
```

| Item | Value |
|------|--------|
| Method path | `lumen_assistant.api.lumen_endpoint.handle_mcp` |
| Transport | MCP StreamableHTTP |
| Protocol | Handshake through `2025-06-18`, plus the later stateless revision in `mcp/protocol.py` |
| Methods | `GET`, `POST`, `HEAD` |
| Discovery | `/.well-known/oauth-protected-resource` and `lumen_assistant.api.oauth_discovery.mcp_discovery` |
| Auth | `Authorization: Bearer <oauth token>` or `Authorization: token <api_key>:<api_secret>` |
| Identity | Tools run as the authenticated Frappe user |

Connect a client:

1. Open **Lumen Settings** and copy the MCP endpoint URL.
2. Add it as a custom connector in Claude Desktop, ChatGPT, Cursor, or another MCP client.
3. Authorize as the ERPNext user who should own the tool calls.

Chat-only tools stay off this endpoint. Browser tools, rich PDF generation, and other Lumen Chat UI tools are stripped before `tools/list` and `tools/call`.

---

## Architecture (end-to-end)

```
┌─────────────────┐     ┌──────────────────┐     ┌────────────────────┐
│  /lumen SPA     │     │  Desk widget     │     │  MCP clients       │
│  www/lumen      │     │  browser tools   │     │  Claude/Cursor/…   │
└────────┬────────┘     └────────┬─────────┘     └─────────┬──────────┘
         │  chat/api/*           │                         │
         ▼                       ▼                         ▼
┌────────────────────────────────────────────┐   ┌────────────────────┐
│         LocalAssistantEngine (Turn)        │   │ MCP StreamableHTTP │
│  route → assemble → provider → tools/HITL  │   │ handle_mcp         │
│  tokens: FAST / WORK / DEEP + Usage Log    │   │ OAuth + rate limit │
└────────────────────┬───────────────────────┘   └─────────┬──────────┘
                     │                                     │
                     └──────────────────┬──────────────────┘
                                        ▼
                         ┌──────────────────────────┐
                         │ ToolRegistry             │
                         │ + PluginManager          │
                         └────────────┬─────────────┘
                                      ▼
┌────────────────────────────────────────────┐
│ Lumen Settings (JSON stores)               │
│ plugins / tools / skills / prompts         │
│ + App Knowledge Entry/Sync (MariaDB)       │
│ + Lumen Knowledge (admin facts)            │
└────────────────────────────────────────────┘
```

### Chat turn flow

1. User sends a message. `chat/api/chat/messages.py` opens a turn and starts the relay (RQ job or thread pool).
2. `LocalAssistantEngine` / `agent.Turn` routes the tier (FAST / WORK / DEEP), loads a lean tool set plus `find_tools` / `load_skill`, and builds the system prompt (skills index, memories, team instructions, custom-app list).
3. Provider call (Gemini / OpenRouter) runs tool calls. Approval / HITL pauses when needed. The loop repeats until the turn ends.
4. The token layer caps tool results, stubs old history, and may compact. Every model call writes **Lumen Chat Usage Log**. The UI shows per-message tokens and cost.
5. Socket.IO streams events to the SPA and widget. Messages and blocks persist.
6. AI replies render with the Lumen mark as the avatar.

### MCP flow

1. Client hits `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`.
2. Auth (OAuth / API key / session) and rate limits run first.
3. A per-request tool registry is built. Chat-UI-only tools are removed.
4. `tools/list`, `tools/call`, prompts, resources, and skills use the same ToolRegistry and the caller's Frappe permissions.

### Knowledge (MariaDB)

- **Lumen App Knowledge Entry / Sync** indexes installed app source and site customisations.
- Incremental by `file_hash` (SHA-1): **Refetch Custom Apps**, daily job, `after_migrate`. Full rebuild is for corruption.
- Search uses `search_app_knowledge` (FULLTEXT when available, LIKE fallback). Custom apps rank first.
- **Lumen Knowledge** stores admin Markdown facts on the same search surface.

See [`lumen_assistant/docs/architecture.md`](lumen_assistant/docs/architecture.md) and [`lumen_assistant/docs/ops.md`](lumen_assistant/docs/ops.md).

---

## Plugins and tools

Six plugins (about 64 registered tools) plus chat meta-tools (`find_tools`, `load_skill`, `save_memory`, `read_file`, `view_file`).

| Plugin | Tools | Role |
|--------|------:|------|
| **core** | 26 | CRUD, search, reports, workflows, email, app knowledge, builder refs |
| **lumen** | 16 | Chat-UI only: browser, PDF, Insights/CRM/Helpdesk (if installed) |
| **migration** | 16 | Import sessions, mapping, dry-run, opening entries, CoA, plans |
| **data_science** | 3 | Sandboxed Python, SELECT SQL (off by default), file/OCR extract |
| **visualization** | 3 | Frappe Dashboard / Dashboard Chart / list |
| **custom_tools** | hooks | External apps via `assistant_tools` in their `hooks.py` |

### Core (high level)

| Area | Tools |
|------|--------|
| Documents | `create_document`, `get_document`, `update_document`, `list_documents`, `delete_document`, `document_action` |
| Search | `search_documents`, MCP `search` / `fetch` |
| Reports | `report_list`, `report_requirements`, `generate_report` |
| Workflow | `run_workflow`, `get_pending_approvals` |
| Schema / apps | `get_doctype_info`, `get_doctype_logic`, `list_installed_apps`, `get_app_overview`, `search_app_knowledge`, `read_app_source` |
| Other | `send_email`, `test_as_user`, `recent_errors`, sandbox/jinja/client API references |

Risky tools (`run_python_code`, `run_database_query`) stay disabled on a fresh install until an admin enables them.

Enable or disable plugins and per-tool ACL in **Lumen Settings** (`plugins_config_json` / `tools_config_json`).

---

## Skills and prompts

| Piece | Count / store | Runtime |
|-------|---------------|---------|
| System skills | **96** (92 markdown files under `lumen_assistant/docs/skills/`) | Index in system prompt; body via `load_skill` (capped) |
| Categories | Documents, Reports, Migration, Analysis, Pages/UI, CRM/Helpdesk, Insights, Admin/Setup, App Knowledge | Settings + MCP resources |
| Types | Tool Usage + Workflow | Chat-UI-only skills filtered from MCP |
| Prompt templates | Seeded categories + templates | MCP prompts + Desk starters (`page_asks`) |

Installed on `after_install` / `after_migrate` from `data/system_skills.json` into Lumen Settings. Other apps can ship skills via `assistant_skills`.

---

## Token optimization

Defaults (Chat Settings): `lean_core_tools=1`, classic mode off, suggested replies off, tool-result cap about 1500 tokens.

| Lever | Behavior |
|-------|----------|
| Tiers | FAST / WORK / DEEP budgets; sticky tier steps down after light turns |
| Context | Cap installed-apps list; stub old tool results; compact long history |
| Skills | FAST: workflow index only; WORK/DEEP: fuller index |
| Accuracy | Howto intent preloads `search_app_knowledge`; `find_tools` synonym + pack boost |
| Metering | Per-call **Lumen Chat Usage Log**; per-message rollup + UI chips; **Lumen Token Usage** report |

API: `lumen_assistant.chat.api.chat.get_message_usage`.

---

## Product surfaces

| Surface | Path |
|---------|------|
| Full chat SPA | `/lumen`, `/lumen/conversations`, `/lumen/settings` |
| Desk widget | Injected on Desk; browser tools need the open tab |
| Lumen Pages | `/app/lumen-pages` |
| Admin | Lumen Settings, Lumen Chat Settings, Audit Log, Usage Log, reports |
| MCP | `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp` |

Branding (name, byline, logo, accent) lives in **Lumen Chat Settings**. An empty logo uses the Lumen mark. A site admin can still override it.

---

## Quick start

### Bench install

```bash
cd frappe-bench
bench get-app https://github.com/aniketduttaAD/lumen-assistant
bench --site <site> install-app lumen_assistant
bench --site <site> migrate
```

Requires Frappe v15/v16, Python 3.10+. **Node 22.12+** only if you rebuild the Vue chat UI. Voice needs `pip install lumen_assistant[voice]`; OCR needs `lumen_assistant[ocr]`.

### Lumen Chat

1. **Lumen Chat Settings** → Gemini or OpenRouter API key.
2. Open `/lumen` or the Desk widget.
3. Optional: **Refetch Custom Apps** after deploying custom code.

### MCP client

1. Copy the MCP endpoint from **Lumen Settings**: `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`.
2. Add it as a custom connector (Claude Desktop, ChatGPT, Cursor) and authorize as the ERPNext user.

---

## Security

- Tools and data access follow the calling user's Frappe roles.
- OAuth 2.0 + PKCE for MCP; sandbox for Python execution; page HTML sanitization.
- Rate limits on chat and MCP; field-level withholding where configured.
- Read-only mode blocks mutating and outbound tools. Deletes need an explicit confirmed force. Outbound mail and unscoped writes ask for approval.
- Audit Log (MCP/tools) + Chat Usage Log (tokens/cost).

---

## Ops and quality

| Item | Where |
|------|--------|
| Health / setup checklist | `lumen_assistant.api.health` |
| MCP endpoint | `lumen_assistant.api.lumen_endpoint.handle_mcp` |
| Knowledge Refetch vs Rebuild | Chat Settings + [`docs/ops.md`](lumen_assistant/docs/ops.md) |
| Changelog | [`lumen_assistant/change_log/v1/v1_0_0.md`](lumen_assistant/change_log/v1/v1_0_0.md) |

---

## Documentation map

| Doc | Contents |
|-----|----------|
| This README | Product overview, MCP endpoint, architecture, plugins/tools/skills, token flow |
| [`lumen_assistant/docs/architecture.md`](lumen_assistant/docs/architecture.md) | MCP vs Chat, engine, registries |
| [`lumen_assistant/docs/ops.md`](lumen_assistant/docs/ops.md) | Knowledge sync, tokens, workers |
| [`lumen_assistant/docs/skills/`](lumen_assistant/docs/skills/) | Model-facing skill pages |
| [`DOCUMENTATION.md`](DOCUMENTATION.md) | Install, surfaces, and the MCP endpoint |
| [`PRIVACY.md`](PRIVACY.md) | Data handling |
| [`TERMS.md`](TERMS.md) | License and operator duties |

---

## License

Copyright (C) 2025–2026 Aniket Dutta. AGPL-3.0-or-later — see [LICENSE](LICENSE).

## Contributing

Open an issue or pull request on the GitHub repository. Include tests for chat engine, tools, and knowledge indexer changes.
