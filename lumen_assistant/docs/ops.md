# Lumen operations

## MCP endpoint

Clients connect to `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`.
Copy the full URL from Lumen Settings. OAuth discovery is `/.well-known/oauth-protected-resource`.

## Health endpoints (`api/health.py`)

| Method | Purpose |
|--------|---------|
| `check` | DB, Redis, queue, Socket.IO, provider key — can a turn run? |
| `metrics` | Usage log + audit aggregates for the last *n* hours |
| `setup_checklist` | First-run checklist with optional `hint` text |

Run as System Manager / Lumen Admin.

## Token policy

Routing bands are **FAST / WORK / DEEP** (`chat/engine/tokens/policy.py`).

- **Classic token mode** (`Lumen Chat Settings.classic_token_mode`) disables
  lean tool loading and tier budgets — keep it off in production unless
  debugging legacy behaviour.
- Limits: per-user and per-site daily token/cost counters in Redis, backed by
  **Lumen Chat Usage Log** rows from `meter.record`.
- Observability fields on each log row include tier, route_reason,
  `tools_loaded_count`, `compacted`, and `prefix_tokens` (pre-call estimate).

## App knowledge index

Storage is **MariaDB** DocTypes (`Lumen App Knowledge Entry` / `Sync`) — not SQLite.
Indexing is incremental by file `file_hash` (unchanged files are skipped).

### Manual sync (custom apps)

1. Open Desk → **Lumen Chat Settings** (System Manager).
2. Click **Refetch Custom Apps**.
3. Wait for the background job; refresh the form and check **Knowledge Index Status**.
4. Optional: open list **Lumen App Knowledge Sync** — per-app Idle/Running/Error, `last_synced`, counts.

That refetches every installed app that is not `frappe` / `erpnext` / `lumen_assistant`
(customer apps and most marketplace apps) **and** re-syncs Desk customisations:
Workflow (states/transitions), custom DocTypes, Notification, Web Form, Client/Server Script,
Custom Field, Property Setter, Webhook, Assignment Rule, Letter Head, dashboards/charts/cards,
Email Template, Auto Email Report, Scheduled Job Type, Auto Repeat, Pages/Workspaces, etc.

Those site records also update on save via DocType hooks, and on migrate / daily rebuild.

From a bench shell:

```bash
bench --site <site> execute lumen_assistant.chat.doctype.lumen_chat_settings.lumen_chat_settings.refetch_app_knowledge
```

### Rebuild vs Refetch

| Action | When to use |
|--------|-------------|
| **Refetch Custom Apps** | Day-to-day after you deploy or edit custom app code. Incremental. |
| **Rebuild Full Knowledge Index** | Corruption, missing rows, or after major indexer changes. Re-parses everything. |

Also runs automatically: `after_migrate` (incremental) and a daily scheduler job.

**Built?** At least one Entry row (`is_built()`). Status: `Lumen Chat Settings.knowledge_index_status`.

## Workers

When **job relay** is enabled, run a worker on the `lumen_relay` queue
(`bench worker --queue lumen_relay`). See `chat/server_setup.py`.

## MCP OAuth (Frappe v15)

On v15, enable authorization-server metadata and (optionally) dynamic client
registration on **Lumen Settings**. On v16+, native OAuth Settings apply;
`utils/oauth_compat.py` routes reads.

