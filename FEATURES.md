# Lumen Assistant — Features

## 1. In-Site AI Chat & Desk Widget
- **Full-Page SPA (`/lumen`)**: Vue 3 chat workspace with conversations, projects, file uploads, rich blocks (tables, ECharts charts, Mermaid diagrams, code blocks), and PWA support.
- **Shadow-DOM Desk Widget**: Floating launcher available across Frappe Desk with page-aware context (knows which DocType/document/report you are viewing).
- **Standalone App Embedding**: Injects the widget into Frappe Helpdesk, Insights, and CRM (`Lumen Widget Embed App`) with permission-checked page context (`HD Ticket`, `CRM Lead`, `CRM Deal`, `Insights` dashboards/charts/queries).
- **Browser Actions**: Can navigate Desk pages, fill forms, and run client-side actions inside the user's active session when approved.

## 2. Custom Apps & Knowledge Base (No Vector DB Required)
- **Automatic App Indexing**: Indexes installed apps (Python AST, `@frappe.whitelist` APIs, `hooks.py`, DocTypes, Reports, Workspaces, Workflows, Print Formats, Web Forms, Notifications, Client/Server Scripts, Custom Fields, Property Setters).
- **Custom Apps Priority**: Automatically ranks custom apps ahead of `frappe` / `erpnext` / `lumen_assistant` so site-specific logic is surfaced first.
- **Curated Knowledge Base (`Lumen Knowledge`)**: Admins can author Markdown knowledge articles with `topic` tags for standard users (`PUBLIC_KINDS`).
- **Incremental & One-Click Rebuild**: SHA-1 `file_hash` and `_record_digest` skip unchanged files/records; updates automatically on `doc_events` (`on_update`/`on_trash`), `after_migrate`, `daily` scheduler, or manually from **Lumen Chat Settings** (**Refetch Custom Apps** / **Rebuild Full Knowledge Index**) with live timestamps in **Lumen App Knowledge Sync**.
- **2-Stage MariaDB `FULLTEXT` Search**: Strict `+word*` matching with relaxed OR fallback and `symbol`/`title` prefix boosting—sub-10ms queries without external embedding models or vector databases.

## 3. MCP Server (ERPNext Authentication Only)
- **StreamableHTTP MCP Endpoint**: `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp` supporting MCP `initialize`, `tools/list`, `tools/call`, `prompts/*`, `resources/*`, `skills/list`, `skills/get`, `tasks/*`, and elicitation confirmations.
- **Native ERPNext Auth**: Uses Frappe's built-in `validate_auth()` (`allow_guest=False`)—supports `Authorization: token <api_key>:<api_secret>`, Basic auth, and active ERPNext session cookies. No OAuth setup required.
- **Tool Safety**: Strips `chat_ui_only` browser tools from external MCP callers and enforces per-IP and per-user rate limits.

## 4. Skills, Plugins & Tools
- **96 Built-In System Skills + External `assistant_skills` Hook**: Stored in `Lumen Settings`, editable in Desk, and automatically pruned when external apps are uninstalled.
- **Modular Plugin Packs**:
  - `core` (`builder`, `app_knowledge`)
  - `lumen` (`crm`, `helpdesk`, `insights`, `browser` — chat-UI only)
  - `visualization` (`dashboards`: `create_dashboard`, `create_dashboard_chart`, `list_user_dashboards`)
  - `data_science` (`analysis`: `run_python_code` in isolated AST/RLIMIT subprocess, `run_database_query` — off by default)
  - `migration` (`migration`: Tally XML & CSV/Excel opening balances/invoices/stock import tools)
  - `custom_tools` (`assistant_tools` hook bridge for external Frappe apps)

## 5. Token Optimizations & Cost Controls
- **Tiered Routing (`FAST` / `WORK` / `DEEP`)**: Routes small talk to lightweight models and steps down automatically after consecutive fast turns.
- **Lean Progressive Tool Loading**: Sends only 3–7 intent-matched tools per turn plus `find_tools` / `load_skill` meta-tools.
- **Prompt Caching & Context Compaction**: Byte-stable prompt prefix snapshots, `VOLATILE_MARK` separation, prior-turn tool result stubbing, per-result (`1,500` tok) and per-turn (`6,000` tok) truncation, automatic summarization + structured `chat_memory`, and `@preset/` cache-control support.
- **Redis Lua Metering**: Atomic per-user and per-site daily token & USD cost limits backed by `Lumen Chat Usage Log`.

## 6. Governance, Security & Operations
- **Write Governance**: Configurable modes (`Read only`, `Auto-approve creates and updates`, `Auto-approve all changes`) with protected DocType deny-lists (`write_policy.py`), confirmation cards for deletes/emails/unscoped writes, and `Lumen Audit Log` / `Lumen MCP Write Log`.
- **Operations & FAQ**: Built-in **Setup Check**, **Usage (7 days)** metrics, **Lumen Activity** / **Lumen Token Usage** reports, and **Lumen FAQ** DocType in Desk.
