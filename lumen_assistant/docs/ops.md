# Lumen operations

## Health endpoints (`api/health.py`)

| Method | Purpose |
|--------|---------|
| `check` | DB, Redis, queue, Socket.IO, provider key — can a turn run? |
| `metrics` | Usage log + audit aggregates for the last *n* hours |
| `setup_checklist` | First-run checklist with optional `hint` text |

Run as System Manager / Assistant Admin.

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

| Action | When to use |
|--------|-------------|
| **Rebuild** | Full scan of installed apps + site customisations. Runs after
  migrate (`enqueue_after_migrate`) or manually from Chat Settings. Use after
  app upgrades or large code changes. |
| **Refetch** | Re-index **custom** site records only (Desk customisations),
  cheaper than a full rebuild. Use after form/script changes without app
  version bumps. |

**Built?** `chat.engine.app_knowledge.is_built()` — at least one Entry row.
Status string: `Lumen Chat Settings.knowledge_index_status`.

## Workers

When **job relay** is enabled, run a worker on the `lumen_relay` queue
(`bench worker --queue lumen_relay`). See `chat/server_setup.py`.

## MCP OAuth (Frappe v15)

On v15, enable authorization-server metadata and (optionally) dynamic client
registration on **Lumen Settings**. On v16+, native OAuth Settings apply;
`utils/oauth_compat.py` routes reads.

## Offline evals

`lumen_assistant/evals/` — score recorded transcripts against fixtures without
a live model (`python lumen_assistant/evals/run.py --fixture … --transcript …`).
