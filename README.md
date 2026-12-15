# Lumen Assistant

> Talk to your ERPNext site. Lumen is a self-hosted Frappe app that gives your team an AI assistant **inside** Desk permissions — via **Lumen Chat** (`/copilot` + widget) and an **MCP server** for Claude, ChatGPT, Cursor, and other clients.

[![License](https://img.shields.io/badge/license-AGPL--3.0-green)](LICENSE)
[![MCP](https://img.shields.io/badge/MCP-2025--06--18-orange)](https://modelcontextprotocol.io)
[![Version](https://img.shields.io/badge/version-1.0.0-blue)](lumen_assistant/change_log/v1/v1_0_0.md)

**Publisher:** Aniket Dutta · **License:** AGPL-3.0 · **Source:** https://github.com/aniketduttaAD/lumen-assistant

---

## What you get

| Door | Who uses it | LLM | Auth |
|------|-------------|-----|------|
| **Lumen Chat** | People on your site (`/copilot`, Desk widget) | Gemini or OpenRouter (admin key) | Logged-in Frappe user |
| **MCP server** | Claude Desktop, ChatGPT, Cursor, … | The client's model | OAuth 2.0 / API key as that ERPNext user |

Both doors share the same **plugins, tools, skills, and permissions**. Tool calls run as the signed-in user. Chat usage is metered per message; MCP calls land in **Lumen Audit Log**.

Ask things like overdue invoices, workflow approvals, “why does this field hide?”, or “what does our custom app do on submit?” — answers can cite `path:line` from the **MariaDB app-knowledge index**.

---

## Architecture (end-to-end)

```
┌─────────────────┐     ┌──────────────────┐
│  /copilot SPA   │     │  Desk widget     │
│  www/copilot    │     │  browser tools   │
└────────┬────────┘     └────────┬─────────┘
         │  chat/api/*           │
         ▼                       ▼
┌────────────────────────────────────────────┐
│         LocalAssistantEngine (Turn)          │
│  route → assemble → provider → tools/HITL    │
│  tokens: FAST / WORK / DEEP + Usage Log      │
└────────────────────┬───────────────────────┘
                     │ ToolRegistry
         ┌───────────┴───────────┐
         ▼                       ▼
┌─────────────────┐     ┌────────────────────┐
│ PluginManager   │     │ MCP StreamableHTTP │
│ plugins/* tools │◄────│ api/lumen_endpoint │
└────────┬────────┘     │ OAuth + rate limit │
         │              └────────────────────┘
         ▼
┌────────────────────────────────────────────┐
│ Lumen Settings (JSON stores)                 │
│ plugins / tools / skills / prompts           │
│ + App Knowledge Entry/Sync (MariaDB)         │
│ + Lumen Knowledge (admin facts)              │
└────────────────────────────────────────────┘
```

### Chat turn flow (basic context)

1. User sends a message → `chat/api/chat/messages.py` opens a turn and starts the **relay** (RQ job or thread pool).
2. `LocalAssistantEngine` / `agent.Turn` **routes** tier (FAST / WORK / DEEP), loads a **lean tool set** (+ `find_tools` / `load_skill`), builds system prompt (skills index, memories, team instructions, custom-app list).
3. Provider call (Gemini / OpenRouter) → tool calls → **approval / HITL** when needed → repeat until done.
4. **Token layer** caps tool results, stubs old history, may compact; every model call writes **Lumen Chat Usage Log** (attributed to `message_id` where possible). UI shows per-message tokens + cost.
5. Socket.IO streams events to SPA/widget; message + blocks persist.

### MCP flow

1. Client hits `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`.
2. Auth (OAuth / API key / session) + rate limits; per-request tool registry (chat-UI-only tools stripped).
3. `tools/list` / `tools/call`, prompts, resources/skills — same ToolRegistry, user permissions.

### Knowledge (not SQLite)

- **Lumen App Knowledge Entry / Sync** — MariaDB InnoDB index of installed app source + site customisations.
- Incremental by `file_hash` (SHA-1): **Refetch Custom Apps**, daily job, `after_migrate`. Full rebuild only for corruption.
- Search via `search_app_knowledge` (FULLTEXT when available, LIKE fallback). Custom apps ranked first.
- **Lumen Knowledge** — admin Markdown facts, indexed into the same search surface.

See [`lumen_assistant/docs/architecture.md`](lumen_assistant/docs/architecture.md) and [`lumen_assistant/docs/ops.md`](lumen_assistant/docs/ops.md).

---

## Plugins and tools

Six plugins (~64 registered tools) + chat meta-tools (`find_tools`, `load_skill`, `save_memory`, `read_file`, `view_file`).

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

Risky tools (`run_python_code`, `run_database_query`) stay **disabled** on fresh install until an admin enables them.

Enable/disable plugins and per-tool ACL live in **Lumen Settings** (`plugins_config_json` / `tools_config_json`).

---

## Skills and prompts

| Piece | Count / store | Runtime |
|-------|---------------|---------|
| System skills | **88** (84 markdown files under `lumen_assistant/docs/skills/`) | Index in system prompt; body via `load_skill` (capped) |
| Categories | Documents, Reports, Migration, Analysis, Pages/UI, CRM/Helpdesk, Insights, Admin/Setup, App Knowledge | Settings + MCP resources |
| Types | Tool Usage + Workflow | Chat-UI-only skills filtered from MCP |
| Prompt templates | Seeded categories + templates (incl. system-admin) | MCP prompts + Desk starters (`page_asks`) |

Installed on `after_install` / `after_migrate` from `data/system_skills.json` into Lumen Settings. Other apps can ship skills via `assistant_skills`.

---

## Token optimization (least tokens, accurate answers)

Defaults (Chat Settings): `lean_core_tools=1`, classic mode **off**, suggested replies **off**, tool-result cap ~1500 tokens.

| Lever | Behavior |
|-------|----------|
| Tiers | FAST / WORK / DEEP budgets; sticky tier **steps down** after light turns |
| Context | Cap installed-apps list; stub old tool results; compact long history |
| Skills | FAST: workflow index only (short); WORK/DEEP: fuller index |
| Accuracy | Howto intent preloads `search_app_knowledge`; `find_tools` synonym + pack boost |
| Metering | Per-call **Lumen Chat Usage Log**; per-message rollup + UI chips; **Lumen Token Usage** report (incl. cost) |

API: `lumen_assistant.chat.api.chat.get_message_usage`.

---

## Product surfaces

| Surface | Path |
|---------|------|
| Full chat SPA | `/copilot`, `/copilot/conversations`, `/copilot/settings` |
| Desk widget | Injected on Desk; browser tools need the open tab |
| Lumen Pages | `/app/lumen-pages` — personal/shared HTML pages beside chat |
| Admin | Lumen Settings, Lumen Chat Settings, Audit Log, Usage Log, reports |

---

## Quick start

### Bench install

```bash
cd frappe-bench
bench get-app https://github.com/aniketduttaAD/lumen-assistant
bench --site <site> install-app lumen_assistant
bench --site <site> migrate
```

Requires Frappe v15/v16, Python 3.10+. **Node 22.12+** only if you rebuild the Vue chat UI.

### Lumen Chat

1. **Lumen Chat Settings** → Gemini or OpenRouter API key.
2. Open `/copilot` or the Desk widget.
3. Optional: **Refetch Custom Apps** after deploying custom code (knowledge index).

### MCP client

1. Copy MCP endpoint from Lumen Admin / Settings.
2. Add as custom connector (e.g. Claude Desktop) → Connect → authorize as ERPNext user.

---

## Security

- Tools and data access follow the **calling user's** Frappe roles.
- OAuth 2.0 + PKCE for MCP; sandbox for Python execution; page HTML sanitization.
- Rate limits on chat and MCP; field-level withholding where configured.
- Audit Log (MCP/tools) + Chat Usage Log (tokens/cost).

---

## Ops & quality

| Item | Where |
|------|--------|
| Health / setup checklist | `lumen_assistant.api.health` |
| Knowledge Refetch vs Rebuild | Chat Settings + [`docs/ops.md`](lumen_assistant/docs/ops.md) |
| Offline evals | `lumen_assistant/evals/` (`run.py` + fixtures) |
| Changelog | [`lumen_assistant/change_log/v1/v1_0_0.md`](lumen_assistant/change_log/v1/v1_0_0.md) |

---

## Documentation map

| Doc | Contents |
|-----|----------|
| This README | Product overview, architecture, plugins/tools/skills, token flow |
| [`lumen_assistant/docs/architecture.md`](lumen_assistant/docs/architecture.md) | MCP vs Chat, engine, registries |
| [`lumen_assistant/docs/ops.md`](lumen_assistant/docs/ops.md) | Knowledge sync, tokens, workers |
| [`lumen_assistant/docs/skills/`](lumen_assistant/docs/skills/) | Model-facing skill pages |
| [`lumen_assistant/evals/`](lumen_assistant/evals/) | Offline transcript scoring |

---

## License

Copyright (C) 2025–2026 Aniket Dutta. AGPL-3.0 — see [LICENSE](LICENSE).

## Contributing

Target `develop` when present; one concern per PR. Prefer tests around chat engine, tools, and knowledge indexer.
