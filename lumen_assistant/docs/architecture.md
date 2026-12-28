# Lumen Assistant — Architecture

Lumen is a Frappe app (`lumen_assistant` v1.0.0) that exposes the same ERP
capabilities through two doors: **Lumen Chat** (in-browser) and an **MCP
server** (external LLM clients). Both run tools as the signed-in Frappe user.

Companion docs: [ops.md](ops.md) (runbooks), [skills/](skills/) (model-facing
playbooks), root [README.md](../../README.md) (product overview).

---

## 1. Big picture

```
┌──────────────────┐   ┌───────────────────┐   ┌────────────────────┐
│  /lumen SPA    │   │  Desk widget      │   │  MCP clients       │
│  www/lumen.*   │   │  browser tools    │   │  Claude/Cursor/…   │
└────────┬─────────┘   └────────┬──────────┘   └─────────┬──────────┘
         │ chat/api/*           │ Socket.IO              │ OAuth / API key
         ▼                      ▼                        ▼
┌────────────────────────────────────┐        ┌─────────────────────┐
│  LocalAssistantEngine (Turn loop)  │        │  MCP StreamableHTTP │
│  route → assemble → provider       │        │  lumen_endpoint     │
│  tools / HITL / token meter        │        │  prompts/resources  │
└─────────────────┬──────────────────┘        └──────────┬──────────┘
                  │                                      │
                  └──────────────┬───────────────────────┘
                                 ▼
                    ┌────────────────────────┐
                    │  ToolRegistry          │
                    │  + PluginManager       │
                    └───────────┬────────────┘
                                ▼
         ┌──────────────────────────────────────────┐
         │  Lumen Settings (JSON stores)            │
         │  plugins / tools / skills / prompts        │
         │  App Knowledge Entry+Sync (MariaDB)      │
         │  Lumen Knowledge · Audit · Usage Log     │
         └──────────────────────────────────────────┘
```

| Door | Entry | LLM | Auth |
|------|-------|-----|------|
| Chat | `/lumen`, Desk widget | Gemini or OpenRouter (site key) | Frappe session |
| MCP | `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp` | Client's own model | OAuth 2.0 / API key / session |

Shared: plugins, tools (minus chat-UI-only on MCP), skills (minus chat-UI-only),
Frappe permissions, audit/usage logging.

---

## 2. Package layout

| Path | Responsibility |
|------|----------------|
| `api/` | MCP endpoint, OAuth helpers, health, Lumen Pages API, admin APIs |
| `mcp/` | MCP server, tool adapter, tasks, skill audience filter |
| `core/` | `ToolRegistry`, `BaseTool`, tool packs, security config |
| `plugins/` | `core`, `data_science`, `migration`, `visualization`, `lumen`, `custom_tools` |
| `chat/` | Chat API, engine, SPA/widget frontend, DocTypes, reports |
| `utils/` | Plugin manager, settings store, migration hooks, sandbox, import helpers |
| `lumen/` | Desk DocTypes (Settings, Audit Log, Import Session, Pages) + Desk page |
| `data/` | Seed JSON: skills, prompt categories/templates |
| `docs/skills/` | Markdown skill bodies (92 files for 96 system skills) |
| `www/` | `/lumen` website routes wrapping the SPA |

---

## 3. Chat turn flow (end-to-end)

```
SPA/Widget
  → messages.start_turn / resume / continue
  → live_turn (Redis snapshot)
  → relay (RQ lumen_relay job or ThreadPool)
  → LocalAssistantEngine.stream_chat
  → agent.Turn.run / .resume
       ├─ tokens.route  (FAST | WORK | DEEP, sticky step-down)
       ├─ tools.initial_tool_names + find_tools / load_skill
       ├─ context.chat_prompt (skills index, memories, team instructions)
       ├─ tokens.assemble.fit (history + tool-result caps)
       ├─ gateway.Call → provider (Gemini / OpenRouter)
       ├─ tool execute (+ approval_policy / HITL pause)
       └─ meter.record → Lumen Chat Usage Log
  → Socket.IO events + BlockBuilder + DB persist
```

### Key modules

| Stage | File(s) |
|-------|---------|
| HTTP entry | `chat/api/chat/messages.py` |
| Live join / seq | `chat/api/chat/live_turn.py` |
| Relay / stream map | `chat/api/chat/relay.py` |
| Engine facade | `chat/engine/client.py` |
| Agent loop | `chat/engine/agent.py` |
| Prompt / history | `chat/engine/context.py` |
| Tools / skills meta | `chat/engine/tools.py` |
| Token policy | `chat/engine/tokens/{policy,route,assemble,gateway,meter}.py` |
| HITL | `chat/approval_policy.py` + Session State pause blob |

### Context the model sees each turn

1. **Static / cached prefix** — base rules, team instructions, capped installed-apps list (custom + frappe/erpnext/lumen_assistant).
2. **Skills index** — id + short description (FAST: workflow-only, shorter budget; WORK/DEEP: fuller). Bodies load via `load_skill` (hard-capped).
3. **Memories** — up to 15 (project-scoped first); optional Redis digest when warm.
4. **History** — newest-first fit; old tool results stubbed; compaction when over budget.
5. **Volatile addendum** — page/signals for this turn (`<<lumen:this-turn>>`).

Small-talk routes to FAST and skips the skills index.

---

## 4. MCP flow

The public MCP URL is `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`. Clients can discover it from `/.well-known/oauth-protected-resource` and `mcp_discovery`.

1. Client POSTs JSON-RPC to `handle_mcp`.
2. Rate limits (IP + user) → authenticate (Bearer OAuth, `token key:secret`, or Desk session).
3. Require `User.lumen_enabled`.
4. For `tools/list` | `tools/call` | task methods: build a **per-request** OrderedDict registry from `ToolRegistry.get_available_tool_instances`, then **drop chat-UI-only** tools (`PluginManager.get_chat_ui_only_tools`). Build failure raises — never returns a silent empty list.
5. Prompts / resources / skills handlers serve Settings JSON (skills filtered by `mcp/skill_audience.py`).

MCP never receives browser tools, rich chat-only document generation, etc. There is no per-client override.

---

## 5. Plugins, tools, packs

Discovery: `utils/plugin_manager.py` scans `plugins/*/plugin.py`, loads enabled set from `settings_store` (`plugins_config_json`; legacy `enabled_plugins_list` is read-only fallback). **core** is always enabled.

| Plugin | ~Tools | Notes |
|--------|-------:|-------|
| **core** | 26 | CRUD, search, reports, workflows, app knowledge, references |
| **migration** | 16 | Import sessions, mapping, dry-run, openings, CoA, plans |
| **data_science** | 3 | Sandboxed Python, SELECT SQL (off by default), file extract |
| **visualization** | 3 | Dashboard, chart, list |
| **lumen** | 16 | **Chat-UI only** — browser, PDF, Insights/CRM/Helpdesk |
| **custom_tools** | hooks | Other apps via `assistant_tools` → `ToolRegistry._get_external_tools` |

Chat meta-tools (not plugins): `find_tools`, `load_skill`, `save_memory`, `read_file`, `view_file`.

Filtering layers for each tool call: plugin enabled → `tools_config_json` enabled → role/user ACL → tool `required_roles` / `check_permission()` → Frappe DocType perms.

Tool packs (`core/tool_packs.py`) group tools for discovery; `find_tools` uses pack boosts + ERP synonym expansion.

---

## 6. Skills and prompts

| Artifact | Location | Runtime |
|----------|----------|---------|
| Manifest | `data/system_skills.json` (96) | Installed into Settings on migrate |
| Bodies | `docs/skills/*.md` (92 files; some shared) | `load_skill` |
| Categories | Documents, Reports, Migration, Analysis, Pages/UI, CRM/Helpdesk, Insights, Admin/Setup, App Knowledge | Admin browse / MCP resources |
| Types | Tool Usage, Workflow | Index ordering |
| Chat-UI-only | Flag on skill + lumen tools | Stripped for MCP |
| Prompt categories/templates | `data/system_prompt_*.json` | MCP prompts + Desk `page_asks` |

Install path: `utils/migration_hooks._install_system_skills` / `_install_system_prompt_*`. External apps: hook `assistant_skills`.

---

## 7. Knowledge base (MariaDB only)

**No SQLite.** Index lives in DocTypes:

| DocType | Role |
|---------|------|
| **Lumen App Knowledge Entry** | One row per symbol/chunk (`file_hash`, content, path, kind) |
| **Lumen App Knowledge Sync** | Per-app status (Idle/Running/Error, counts, last_synced) |
| **Lumen Knowledge** | Admin Markdown facts → indexed as kind `lumen_knowledge` |

Indexer: `chat/engine/app_knowledge/indexer.py`

| Trigger | Behaviour |
|---------|-----------|
| `after_migrate` | `enqueue_after_migrate` — incremental apps (migrated/custom) + incremental site records; ensure FULLTEXT index |
| Daily scheduler | Incremental rebuild |
| **Refetch Custom Apps** | Custom apps (`full=False`) **+** all site customisation DocTypes |
| **Rebuild Full** | Wipe file rows / full reparse — corruption / major schema only |
| Desk `on_update` / `on_trash` | Site records: Workflow, custom DocType, Notification, Web Form, scripts, Custom Field, Property Setter, Webhook, Assignment Rule, Letter Head, dashboards, … |

Search: `search_app_knowledge` → FULLTEXT (`lumen_ak_content_ft`) when present, else LIKE; custom apps ranked first.

Secondary apps (not “custom” for refetch priority): `frappe`, `erpnext`, `lumen_assistant`.

---

## 8. Token optimization and metering

| Piece | Role |
|-------|------|
| Tiers | FAST / WORK / DEEP budgets (`tokens/policy.py`) |
| Lean tools | Default on; intent preload for howto/report |
| Assemble | Cap tool results, stub history, fit newest-first |
| Sticky step-down | After consecutive FAST-classifiable turns, drop WORK/DEEP floor |
| Classic mode | Off in prod — disables lean budgets |
| Usage Log | One row per model call (`meter.record`) |
| Message rollup | `message_totals` / `get_message_usage` — prompt/cached/out/thinking/tool_prompt/cost |
| Report | **Lumen Token Usage** (group by Message, includes cost) |
| UI | Message footer token chips + daily CreditMeter |

Compaction and suggested-reply calls should carry the triggering `message_id` so per-message totals stay accurate.

---

## 9. Important DocTypes

| Module | DocTypes |
|--------|----------|
| Lumen | Settings, Audit Log, Import Session (+ children), Import Key Map, MCP Task, Page (+ Role/DocType children) |
| Chat | Conversation, Message, Project, Session State, Settings, Usage Log, User Preferences, Knowledge, App Knowledge Entry/Sync, File Text, Widget Embed App |

Settings JSON fields (on **Lumen Settings**): `plugins_config_json`, `tools_config_json`, `skills_config_json`, `prompts_config_json`, `prompt_categories_json`.

---

## 10. Frontend surfaces

| Surface | Source | Notes |
|---------|--------|-------|
| SPA | `chat/frontend` → `public/chat/spa` | `/lumen` |
| Widget | `chat/frontend/src/widget` → `public/chat/widget-app` | Desk inject |
| Pages UI | `PagesView.vue` + Desk `lumen-pages` | Personal/shared HTML pages |
| Onboarding / discover | SPA components | Gated by health checklist where wired |

Build: Node 22.12+; `bench build --app lumen_assistant`.

---

## 11. Security model

- Every tool executes as the authenticated user; Frappe DocType/field rules apply.
- Sandbox for `run_python_code` (`utils/sandbox_*`, subprocess).
- Page HTML/CSS sanitization (`api/lumen_page.py`).
- OAuth PKCE for MCP; SPA security headers (`chat/utils/security_headers.py`).
- Rate limits: chat (`chat/api/_rate_limits.py`), MCP IP/user.
- Roles: System Manager, Lumen Admin, Lumen User (+ Auditor for audit).
- Risky tools disabled on install (`_disable_risky_tools`).

---

## 12. Install / migrate hooks

`hooks.py` → `utils/migration_hooks.after_install` / `after_migrate`:

1. Refresh plugin/tool discovery (`ToolRegistry`, not a legacy enhanced registry).
2. Seed prompt categories/templates + system skills.
3. Sync plugin/tool config rows; enable migration plugin on fresh install.
4. Ensure app-knowledge FULLTEXT index; enqueue knowledge sync.
5. Chat `after_install` seeds Chat Settings defaults (lean tools, classic off).

Patches: **none** for v1.0.0 — schema from DocType JSON + hooks only.

---

## 13. Design rules (production)

1. **One tool registry**, two audiences — strip chat-UI-only at the MCP boundary.
2. **Least tokens ≠ cut facts** — lean declarations + retrieval (`search_app_knowledge`) over guessing.
3. **Knowledge is incremental MariaDB** — prefer Refetch; full rebuild is rare.
4. **Meter every model call**; attribute to `message_id` when the call serves a chat turn.
5. **No hosted relay** — providers are Gemini/OpenRouter (chat) or the MCP client's model.

