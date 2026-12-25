# Site Health Check

Read-only ERPNext setup audit. **Change nothing** during the check — fixes go through `setup-change-protocol` afterward.

**Not** one broken invoice (debug directly). **Not** server performance tuning.

## When

"Health check", "audit setup", "ready for go-live?", handover from another admin.

## Flow

```
1. Scope — list_documents Company (name, country, default_currency, abbr)
   └─ Multiple companies? ask_user (include "All companies")
2. What applies?
   ├─ Stock: any enabled stock Item
   ├─ Sell/buy: invoices or user said so
   └─ India GST: GST Settings exists + company country India
3. Run sections below (batch reads; helpers must use this skill's severities)
4. Report (summary counts → table by severity + links → skipped sections)
5. Offer fixes via setup-change-protocol OR scheduled re-check — stop
```

**Severity:** **Critical** = txn fails/wrong GL today. **Warning** = works, will hurt. **Note** = housekeeping.

## A. Company defaults — `get_document("Company", name)`

| Empty / bad | Severity |
|-------------|----------|
| `default_receivable_account`, `default_payable_account` | Critical |
| `round_off_account`, `round_off_cost_center` | Critical |
| Perpetual inventory on + missing `stock_adjustment_account` / `stock_received_but_not_billed` | Critical |
| `default_income_account`, `default_expense_account`, `cost_center` | Warning |
| `exchange_gain_loss_account` with foreign currency parties/lists | Warning |
| India: `tax_id` / gstin / gst_category | Critical; elsewhere tax_id Note |
| `default_letter_head` + no default Letter Head | Note |

Follow-up: `list_documents` Account for every referenced account — **group, disabled, or wrong company = Critical**.

## B. Fiscal year

Covers today for company → else **Critical**. End within 45 days and no next year → **Warning**. Empty `companies` on FY = all companies.

## C. Taxes

Missing enabled Sales/Purchase tax template for company → **Warning** if they sell/buy. No default template → **Note**. India: missing GST templates → point to GST Settings, never hand-build.

## D. Stock (if used)

`Stock Settings`: `allow_negative_stock=1` → **Warning**; empty valuation/default warehouse → **Note**.  
Negative `Bin` qty → **Critical** (count + worst 10). No enabled leaf warehouse → **Critical**. Perpetual + warehouse without account and no `default_inventory_account` → **Critical**. Stock items with `valuation_rate <= 0` → **Note** (count).

## E. Selling / buying defaults

Empty defaults on Selling/Buying Settings → **Note**. Default price list disabled → **Warning**.

## F. System (System Manager only; skip quietly otherwise)

`System Health Report` if present: scheduler Inactive/Process Not Found → **Critical**; Dormant → **Note**; failing jobs / failed emails / no onsite backups → **Warning**. No default outgoing Email Account → **Warning**.
Also check, still read-only: scheduler enabled; background workers; Email Queue Error/Not Sent in the last day → **Warning**; Error Log rows from today → **Note** with count; last backup older than 2 days → **Warning**.
<!-- Loaded by load_skill. Adds operational scheduler/email/error/backup checks. User instruction: Implement the plan as specified. -->

## G. Stale drafts

`docstatus=0` and `posting_date` older than 30 days ago on SI, PI, DN, PR, JE → **Note** per doctype (count).

## H. Customisations (if asked)

Split **site-made** vs **app-installed** (`is_system_generated`, standard module). Count only site-made. Don't guess.

## Report format

1. One-line count (critical / warning / note).  
2. Table: Severity | Area | Finding | Why | Link (`/app/...`).  
3. Skipped sections + reason.  
Business language, not field dumps.

## Rules

- Singles: `get_document("Stock Settings", "Stock Settings")`.  
- Permission error / empty read ≠ "missing" — say couldn't check.  
- No mid-check fixes; no full negative-stock dump; skip stock/GST if N/A.