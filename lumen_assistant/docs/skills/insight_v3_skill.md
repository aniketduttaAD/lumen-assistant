---
name: insights-dashboard
description: >
  Use this skill whenever the user wants to create, build, set up, or fix a dashboard
  in Frappe Insights (also called "Insights", "Frappe Insights v3", or the analytics module).
  Trigger on phrases like: "create an Insights dashboard", "build a dashboard in Insights",
  "add a chart to a workbook", "create a workbook", "set up analytics in Insights",
  "Insights is showing errors", "column does not exist in chart", "dashboard not showing",
  "chart is empty in Insights". This skill contains critical pitfalls that WILL be hit
  without it — always load it before attempting any Insights dashboard work.
---

# Frappe Insights v3 — Dashboard Creation Skill

## Overview

Frappe Insights v3 uses a **Workbook-centric** architecture. Everything lives inside a Workbook:
queries, charts, and dashboards. There are several legacy doctypes that look similar but are
wrong — using them is the #1 source of errors. This skill documents the correct path and every
known pitfall.

---

## Critical: Right vs Wrong Doctypes

This is the most important thing to get right. There are legacy v1/v2 doctypes that still exist
in the database but are NOT used by the Insights v3 UI.

| Purpose | ✅ CORRECT (v3) | ❌ WRONG (legacy) |
|---|---|---|
| Workbook container | `Insights Workbook` | — |
| Query | `Insights Query v3` | `Insights Query` |
| Chart | `Insights Chart v3` | `Insights Chart` |
| Dashboard | `Insights Dashboard v3` | `Insights Dashboard` |

**Always use the v3 doctypes.** The legacy `Insights Dashboard` doctype will save without error
but will never appear in the Insights UI. The workbook will show "Dashboard not found".

---

## Architecture: How the Pieces Fit Together

```
Insights Workbook (e.g. name=496)
├── queries JSON field  ← manifest listing all Query v3 docs
├── charts JSON field   ← manifest listing all Chart v3 docs
├── dashboards JSON field ← manifest listing all Dashboard v3 docs
│
├── Insights Query v3 (workbook=496)   ← SQL that fetches data
├── Insights Chart v3 (workbook=496)   ← visual config referencing a query
└── Insights Dashboard v3 (workbook=496) ← grid layout referencing charts
```

The Workbook's `queries`, `charts`, and `dashboards` fields are **JSON manifests** that the UI
reads to populate the sidebar and tabs. If these are null or stale, the UI shows empty
placeholders even though the underlying documents exist in the DB.

---

## Step-by-Step Creation Process

### Step 1: Create the Workbook

```python
create_document(doctype="Insights Workbook", data={"title": "My Analytics"})
# Returns: name=497 (autoincrement integer)
```

Note the returned integer `name` — all child docs reference it as a string.

### Step 2: Create Queries (use native SQL — always)

**Always use native SQL queries.** The builder query type (`is_builder_query=1`) has a known bug:
column names become ambiguous after JOINs and the summarize operation fails with
"Column name does not exist in the table". Native SQL is reliable and matches how all
existing working workbooks (CRM, Helpdesk, Finance) are built.

```python
create_document(
  doctype="Insights Query v3",
  data={
    "title": "Issues by Project",
    "workbook": "496",          # string, even though it's an integer
    "is_native_query": 1,
    "is_builder_query": 0,
    "is_script_query": 0,
    "operations": json.dumps([{
      "data_source": "Site DB",
      "raw_sql": "SELECT rp.project_name, COUNT(ri.name) AS `Total Issues` FROM `tabRedmine Issue` ri INNER JOIN `tabRedmine Project` rp ON ri.redmine_project = rp.name GROUP BY rp.project_name ORDER BY `Total Issues` DESC LIMIT 50",
      "type": "sql"
    }])
  }
)
# Returns name like "1v34po75e2"
```

**SQL column naming rules:**
- Use backtick-quoted aliases for multi-word columns: `` COUNT(name) AS `Total Issues` ``
- The alias name must exactly match what you reference in the chart config
- Keep single-word columns lowercase with no spaces (e.g. `project_name`, `Status`, `Priority`)

### Step 3: Create Charts with Correct Config Schema

Chart config depends on chart type. Use the exact schema below — wrong keys cause silent
rendering failures or "column does not exist" errors.

#### Bar / Row chart config
```json
{
  "filters": {"filters": [], "logical_operator": "And"},
  "limit": 50,
  "order_by": [],
  "x_axis": {
    "dimension": {
      "column_name": "project_name",
      "data_type": "String",
      "dimension_name": "project_name",
      "label": "project_name",
      "value": "project_name"
    }
  },
  "y_axis": {
    "series": [{
      "measure": {
        "aggregation": "sum",
        "column_name": "Total Issues",
        "data_type": "Integer",
        "measure_name": "Total Issues"
      }
    }],
    "show_axis_label": true,
    "show_data_labels": true,
    "stack": false
  }
}
```

#### Donut / Pie chart config
```json
{
  "filters": {"filters": [], "logical_operator": "And"},
  "limit": 100,
  "order_by": [],
  "show_inline_labels": true,
  "label_column": {
    "column_name": "Status",
    "data_type": "String",
    "dimension_name": "Status",
    "label": "Status",
    "value": "Status"
  },
  "value_column": {
    "aggregation": "sum",
    "column_name": "Total Issues",
    "data_type": "Integer",
    "measure_name": "Total Issues"
  }
}
```

#### Number card config

**CRITICAL: `measure_name` is the label displayed on the card.** Do NOT use the auto-generated
format `"sum_of_ColumnName"` — it renders literally as the label. Always set it to a clean
human-readable string like `"Total Leads"` or `"Active Pipeline"`.

Use `"shorten_numbers": true` for large values (millions, lakhs) so they display as `₹99L`
instead of `99,34,480`.

```json
{
  "date_column": {},
  "filters": {"filters": [], "logical_operator": "And"},
  "limit": 100,
  "number_column_options": [],
  "number_columns": [{
    "aggregation": "sum",

> Further edge cases and long examples were trimmed for token cost. Prefer tool error messages and parameter tables above; call the tool and read its response when unsure.
