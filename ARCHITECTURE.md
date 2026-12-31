# Lumen Assistant — End-to-End Architecture

## 1. High-Level System Map

```mermaid
flowchart LR
    UI["Lumen SPA (/lumen) & Desk Shadow-DOM Widget"] -->|REST + Socket.IO| API["chat/api/ (messages, sessions, settings)"]
    Embed["Standalone Apps (Helpdesk / Insights / CRM)"] -->|widget_embed.js| API
    API --> Dispatch{"relay_dispatch.use_job_relay()"}
    Dispatch -->|lumen_relay worker live| RQ["RQ Worker (relay_job.py)"]
    Dispatch -->|No lumen_relay worker| Pool["In-Process Relay Pool (relay.py)"]
    RQ --> Engine["LocalAssistantEngine (chat/engine/client.py)"]
    Pool --> Engine
    Engine --> Turn["Turn (chat/engine/agent.py)"]
    Turn --> Tokens["tokens/ (policy, route, estimate, assemble, meter, gateway)"]
    Tokens --> Providers["GeminiProvider / OpenRouterProvider"]
    Turn --> Registry["ToolRegistry + PluginManager"]
    Registry --> AK["app_knowledge (MariaDB FULLTEXT + AST)"]
    MCP["External MCP Clients"] -->|ERPNext Auth: token api_key:secret| Endpoint["api/lumen_endpoint.py (handle_mcp)"]
    Endpoint --> MCPServer["mcp/server.py"]
    MCPServer --> Registry
```

---

## 2. Chat Request & Streaming Flow

1. **Frontend (`lumen_assistant/chat/frontend/`)**:
   - Builds 5 Vite bundles: `public/chat/spa/`, `public/chat/widget-app/`, `public/js/lumen_page_charts.js`, `lumen_page_frame.js`, and `lumen_page_frame_host.js`.
   - Desk loads `widget_loader.js` via `app_include_js` (`hooks.py`); standalone apps receive `widget_embed.js` via `after_request` (`chat/embed/inject.py`).
2. **HTTP Entry (`chat/api/chat/messages.py`)**:
   - `send_message()` validates permissions, GDPR restrictions, message length, and attachments, persists the user `Lumen Chat Message`, builds `page_addendum` / `client_signals`, and calls `_start_relay()`.
3. **Relay Dispatch (`chat/api/chat/relay_dispatch.py` & `relay.py`)**:
   - If `relay_in_background_job` is enabled **and** `lumen_relay` queue has live workers, enqueues `relay_job.py`; otherwise falls back cleanly to the bounded in-process thread pool (`_relay_pool`).
   - Streams normalized events (`stream_chunk`, `tool_call_start`, `tool_result`, `approval_required`, `stream_complete`) via Socket.IO and persists the assistant `Lumen Chat Message`.

---

## 3. Chat Engine & Token Optimization Pipeline (`chat/engine/`)

1. **Routing (`tokens/route.py`, `tokens/policy.py`)**:
   - Classifies each turn into `FAST`, `WORK`, or `DEEP` (with sticky step-down after consecutive fast turns).
2. **Prompt Assembly (`context.py`, `tokens/assemble.py`, `chat_memory.py`)**:
   - **Static prefix**: `BASE_PROMPT` + `_installed_apps_lines()` + `team_instructions`.
   - **Cached user snapshot**: `context.chat_prompt()` caches the user/skills/memory block on `Lumen Chat Conversation.prompt_snapshot` keyed by `prompt_signature(...)` for prompt-cache stability.
   - **Volatile split**: `VOLATILE_MARK` separates per-turn context (date, active Desk page, attached files) into the user turn rather than mutating `system_instruction`.
   - **History & Compaction**: `assemble.stub_results()` replaces older tool outputs with compact stubs; when history exceeds `24,000` tokens, `Turn._compact()` summarizes older turns via `gateway.short("compaction")` and preserves key facts in `chat_memory`.
   - **Truncation**: `assemble.cap_tool_result()` enforces `1,500` tokens per tool result (configurable) and `6,000` tokens per turn.
3. **Metering & Providers (`tokens/meter.py`, `tokens/gateway.py`, `providers/`)**:
   - `meter.reserve()` atomically checks/increments daily user and site token/cost counters in Redis via Lua script, settling actual usage into `Lumen Chat Usage Log`.
   - `Turn._thinking()` returns `None` when `thinking_enabled=False` or `reasoning_effort="off"`, preventing hidden reasoning-token billing on Gemini and OpenRouter.
   - `OpenRouterProvider._body()` injects `cache_control: {"type": "ephemeral"}` for `anthropic/`, `claude`, and `@preset/` models.

---

## 4. Custom Apps & Knowledge Base (`chat/engine/app_knowledge/`)

- **Storage**: MariaDB DocTypes `Lumen App Knowledge Entry` and `Lumen App Knowledge Sync`.
- **Extraction (`indexer.py`)**: Parses Python AST (`@frappe.whitelist`, controllers, `hooks.py`), JSON metadata (DocTypes, Reports, Workflows, Workspaces, etc.), and 27 live `SITE_RECORDS` DocTypes (including `Lumen Knowledge` and `Lumen Page`). Uses SHA-1 `file_hash` and `_record_digest` so unchanged files/records are skipped.
- **Triggers**: `doc_events` (`on_update`/`on_trash`), `after_migrate` (`ensure_fulltext_index()` + `enqueue_after_migrate`), `daily` scheduler (`enqueue_rebuild`), and manual Desk buttons in **Lumen Chat Settings**.
- **Search (`__init__.py`)**: 2-stage MariaDB `FULLTEXT` query (`lumen_ak_content_ft` on `title, summary, content, path, symbol`): strict `+word*` first, relaxed OR `word*` fallback on multi-word queries, ranked by custom apps first, `symbol`/`title` prefix boost, and `FULLTEXT` score.

---

## 5. MCP Server, Skills, Plugins & Governance

- **MCP Endpoint (`api/lumen_endpoint.py` → `mcp/server.py`)**:
  - `@mcp.register(allow_guest=False)` relies on Frappe/ERPNext's native `validate_auth()` (`Authorization: token <api_key>:<api_secret>`, Basic auth, or session cookie).
  - Builds an isolated per-request tool registry, strips `chat_ui_only` tools, and enforces rate limits.
- **Plugins (`utils/plugin_manager.py`, `core/tool_registry.py`)**:
  - Discovers built-in plugins (`core`, `lumen`, `visualization`, `data_science`, `migration`, `custom_tools`) plus external `assistant_tools` hooks.
  - `after_app_install`, `after_app_uninstall`, and `before_app_uninstall` keep tool caches, `skills_config_json`, and `tools_config_json` aligned.
- **Write Governance (`chat/write_policy.py`, `chat/approval_policy.py`)**:
  - Blocks writes to protected system DocTypes, enforces `Read only` / approval modes, and logs actions to `Lumen Audit Log` and `Lumen MCP Write Log`.
