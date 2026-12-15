# Guided Setup

Conversation-led ERPNext setup from business answers (not the first-run **setup wizard** — that must finish in the browser first). **Not** data migration → `migrate-data`.

## When

- "Set up ERPNext", new install, new branch/warehouse/company (same legal entity = one Company + cost centres, not one Company per branch).

## Decision tree

```
Start
├─ load_skill("site-health-check") (or reuse findings) — skip what already exists
├─ ask_user: business questions, 2–3 at a time (plain language)
│  ├─ Entities → separate books = separate Companies; branches = Cost Centres (+ India: Address per GSTIN)
│  ├─ Stock? → locations; batches/serial?
│  ├─ Sell/buy? → price lists; taxes
│  ├─ Approvals? → thresholds / roles
│  └─ Docs? → numbering; extra fields on forms
├─ Show setup plan by area (user may reorder/drop)
└─ For each area → setup-change-protocol
   ├─ Approvals → set-up-approval-workflow
   ├─ Numbering → configure-naming-series
   ├─ Fields → add-custom-field
   ├─ Save/submit rules → server-script; form behaviour → client-script
   ├─ Print → print-format; report → custom-report; alerts → notification-setup
   └─ Re-run site-health-check; show before/after counts
```

## Quick reference (names get company abbr, e.g. `AT`)

- **Warehouse:** `warehouse_name`, `parent_warehouse` = `All Warehouses - AT`, `company`, leaf `is_group: 0`.  
- **Cost centre:** root ≈ `Company - AT`; default leaf often `Main - AT`.  
- **Fiscal year:** `year`, `year_start_date`, `year_end_date`; empty `companies` = all companies.  
- **Price list:** `price_list_name`, `currency`, `selling`/`buying`, `enabled`.  
- **Tax template (non-India):** `title`, `company`, `taxes[]` with existing leaf `account_head` under Duties and Taxes.

## Gotchas

- **India:** GST templates/accounts come from India Compliance — never hand-build; point to GST Settings.  
- **Second company:** prefer `create_chart_of_accounts_based_on: "Existing Company"`.  
- **Valuation method** (FIFO/Moving Average) before first stock txn; **batch/serial** per item before stock on that item.  
- Passwords, logos, email passwords → user sets in Desk (`browser_navigate_to`); never passwords in chat.  
- Don't restructure COA in chat — accountant job.

## Don't

- One giant 60-row plan; ERP jargon before business questions; Company per branch of one legal business.