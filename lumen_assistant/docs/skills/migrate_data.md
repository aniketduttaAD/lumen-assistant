# Migrate Data

Use for any request to bring data into ERPNext (files, Tally/Zoho/etc., opening stock/balances/invoices). Follow this order every time; tool details live in each `*-usage` skill.

## Choose a path

```
User request
├─ Chart-of-accounts file? (accounts + parent groups — COA Importer / Tally / Zoho layout)
│  └─ NOT a plain Account import → load_skill("import-chart-of-accounts-usage")
│     → dry_run_import(..., chart={"company":...}) → import_chart_of_accounts / replace_chart_of_accounts
│     → BEFORE all other files; not in a migration plan; no old-ID column on COA
├─ Two+ files OR user wants one approval at the end?
│  └─ Migration plan (table below)
└─ One file, step by step?
   └─ Single-file workflow (table below)
```

When unsure, ask. **Default to a plan for 2+ files.**

## Migration plan (ask once, run once)

| # | Step | Tool | Done when |
|---|------|------|-----------|
| 1 | Open session per file | `start_import_session` | Each file has `session_id` |
| 2 | Group & order | `plan_migration` | User saw order; opening cut-off on `opening_setup` if needed |
| 3 | Map all files | `get_import_schema` + `set_column_mapping`; opening: `set_opening_*` only (not schema) | Every file mapped; ask only where unsure |
| 4 | All questions | `dry_run_import` with `plan` | One grouped Q list; repeat until `ready` |
| 5 | One approval | `run_migration_plan` | User approved |
| 6 | Follow progress | `dry_run_import` with `plan` only (report; never re-run plan) | Completed / Partial / Stopped / Failed |
| 7 | Sign-off | `migration-sign-off` | Report + PDF |

Plan handles **order** (masters → dependents → opening), **cross-file link counts**, **missing masters** (no `create_document` in a plan), **failure rule** (leave_out / stop). Stop: `stop_migration_plan`. **No user questions while running.**

## Single-file workflow

| # | Step | Tool | Done when |
|---|------|------|-----------|
| 1 | Session | `start_import_session` | `session_id`, columns, row count |
| 2 | Mapping | `get_import_schema` → `set_column_mapping` | User agreed mapping |
| 3 | Cleaning | `dry_run_import` → fixes | Every failure group decided |
| 4 | Dry run | `dry_run_import` | `Ready to Import` |
| 5 | Missing masters | `create_document` + `import_session` → dry run again | No blocking groups |
| 6 | Import | `start_import` (user asked) | Not still Importing |
| 7 | Failed rows | same session: dry run / `failed_rows_file` / `start_import` | Imported or left out with reason |
| 8 | Sign-off | `migration-sign-off` | Report + PDF |

**Same session** for retries — never open a new session for failed rows.

## Opening balances (not `start_import`)

| Data | Map (step 2) | Import (step 6) |
|------|--------------|-----------------|
| Stock at cut-off | `set_opening_stock` | `import_opening_stock` |
| Unpaid AR/AP | `set_opening_invoices` | `import_opening_invoices` |
| Trial balance | `set_opening_balances` | `import_opening_balances` |

Ask **company** and **cut-off date** once (never guess). In a plan: `plan_migration` `opening_setup` (single cut-off card).

## Cross-file order (no plan)

1. Client COA (dedicated flow)  
2. Setup masters (terms, groups, territories, warehouses, UOMs, price lists)  
3. Customers, Suppliers, Items  
4. Item Prices, Addresses, Contacts  
5–7. Opening stock, opening invoices, opening balances (any order among 5–7)  
8. Sign-off  

**Named company in the request = that company** — map old "entity" codes with a map fix; else fill Company.

## Hard rules

- **Tool fails** → report error in tool's words; stop. Never bulk `create_document` / `update_document` except step-5 missing masters.  
- **No helper/delegate** for import steps — user's approvals stay in this chat.  
- **No full-file reads** — use import tool summaries only.  
- **Opening stock** = Stock Reconciliation (Opening Stock), not Stock Entry.  
- **Emails muted** on dry run / `start_import` only — not on per-record `create_document`.  
- **Don't guess** mappings/values; use `ask_user` and listed `closest` names.