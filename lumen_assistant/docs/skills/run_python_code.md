---
name: run-python-code-usage
description: "Sandboxed Python execution — actual available libraries, date handling pitfalls, permission-checked frappe API, tools API, security restrictions"
---

# How to Use run_python_code

## Overview

The `run_python_code` tool executes Python code in a sandboxed environment.
Use it for analytics — fetch data, run calculations, and analyse results in a single call.
**Every read runs as the calling user: their roles, User Permissions and sharing apply, exactly as in Desk.
Raw SQL (`frappe.db.sql`) is not available — it cannot be permission-checked.**

This tool is off on new installs. If it is not available, say so and use the record and report tools; an administrator can turn it on in Lumen Settings.

## Reporting numbers

Only report figures a successful run of this tool computed. Fetch the rows inside
the code (`tools.get_documents` or `data_query`); never paste rows from an earlier
tool result into the script as literals. If the tool returns an error, say the
calculation failed. Do not retype or estimate the totals.

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `code` | string | **Yes** | — | Python code (NO import statements) |
| `timeout` | integer | No | 30 | Timeout in seconds (max: 300) |
| `capture_output` | boolean | No | `true` | Capture print output |
| `return_variables` | array | No | — | Variable names to return. Set this: returning every variable serialises the whole frame, and one value JSON cannot encode used to discard the printed result. |
| `data_query` | object | No | — | Pre-fetch records as `data` list variable |

---

## Pre-loaded Libraries — No Imports Needed (All Tested)

| Variable | Library | Status |
|----------|---------|--------|
| `pd` | pandas | ✅ Full DataFrame, groupby, merge, dt accessor |
| `np` | numpy | ✅ Arrays, math |
| `frappe` | Permission-checked subset | ✅ get_list/get_all/get_doc, frappe.db.get_value/count/exists, frappe.utils helpers — see frappe section |
| `math` | math | ✅ sqrt, floor, ceil, log |
| `json` | json | ✅ dumps, loads |
| `re` | re | ✅ Pattern matching |
| `statistics` | statistics | ✅ mean, median, stdev |
| `random` | random | ✅ random, randint, choice |
| `datetime` | datetime module | ⚠️ Use carefully — see datetime section |
| `tools` | Lumen tools API | ✅ All methods now work — see tools section |
| `collections`, `itertools`, `functools` | stdlib | ✅ Counter, defaultdict, groupby, reduce, … |
| `heapq`, `bisect`, `copy`, `string` | stdlib | ✅ |

Importing these is optional. `import collections`, `import numpy as np` and
`from collections import Counter, defaultdict` (one statement per line, also
inside functions) bind the names from the pre-loaded modules, as does
`from frappe.utils import flt`. Imports of anything else are rejected.

### NOT available — these are NOT pre-loaded despite what the tool description says

| Name | Alternative |
|------|-------------|
| `plt` / `matplotlib` | Plots cannot be rendered back — use `create_dashboard_chart` / `create_dashboard` tools |
| `sns` / `seaborn` | Same as above |
| `plotly` (`go`, `px`) | Same as above |
| `scipy` (`stats`) | Use `statistics` or `np` for basic stats |
| `operator` | Use inline operators directly (`+`, `>`, etc.) |
| `dir()` | Not available |
| `repr()` | Use `str()` |
| `format()` builtin | Use f-strings: `f"{val:.2f}"` |
| `any()` / `all()` | Use `np.any()` / `df.any()` |

### Confirmed available builtins

`str`, `int`, `float`, `len`, `list`, `dict`, `set`, `tuple`, `range`,
`enumerate`, `zip`, `map`, `filter`, `sorted`, `sum`, `min`, `max`,
`abs`, `round`, `bool`, `type`, `isinstance`, `hasattr`, `print`

`getattr`, `setattr`, `eval`, `exec`, `compile`, `open`, `globals`, `vars` and `dir`
are **not** available — see Security Blocks below.

---

## tools.* API — All Working (Tested)

All Lumen tool methods now work inside `run_python_code`. Data comes back as plain
Python dicts — pass directly to `pd.DataFrame()` with no conversion needed.

### tools.get_documents() ✅

```python
result = tools.get_documents("Lead",
    filters={"status": "Opportunity", "creation": [">=", "2025-01-01"]},
    fields=["name", "status", "lead_owner", "source", "industry"],
    limit=500)

if result['success']:
    df = pd.DataFrame(result['data'])  # data is already plain dicts
    print(df['status'].value_counts().to_string())
```

Filter operators: `=`, `!=`, `>`, `<`, `>=`, `<=`, `in`, `not in`, `like`, `between`

### tools.get_document() ✅

```python
result = tools.get_document("Lead", "CRM-LEAD-2025-00033")
if result['success']:
    doc = result['data']   # plain dict with all 71+ fields
    print(doc['lead_name'], doc['status'], doc['industry'])
```

### tools.generate_report() ✅

```python
result = tools.generate_report("Lead Owner Efficiency",
    filters={"from_date": "2025-04-15", "to_date": "2026-04-15"})

if result['success']:
    df = pd.DataFrame(result['data'])
    # result also has: result['columns'], result['filters_applied']
    print(df.to_string())
```

### tools.list_reports() ✅

```python
result = tools.list_reports(module="CRM")   # or leave module empty for all
if result['success']:
    for r in result['reports']:
        print(r['name'], r['report_type'])
```

### tools.get_report_info() ✅

```python
result = tools.get_report_info("Lead Owner Efficiency")
if result['success']:
    print(result['report_name'])
    print(result['report_type'])
    for col in result.get('columns', []):
        print(col)
```

### tools.get_doctype_info() ✅

```python
result = tools.get_doctype_info("Lead")
if result['success']:
    fields = result['fields']   # list of dicts with fieldname, label, fieldtype, options
    for f in fields:
        print(f['fieldname'], f['fieldtype'])
```

### MCP tool names on `tools` ✅

The MCP tool names work too, with the same arguments and results as the tool:
`tools.list_documents(doctype, filters, fields, limit, offset, order_by, group_by, aggregate)`,
`tools.report_list(query, limit, module, report_type)`, `tools.report_requirements(report_name)`
and `tools.search_documents(query, doctype, purpose, filters, limit)`.

### tools.search() ✅

```python
result = tools.search("Acme", doctype="Customer", limit=10)
if result['success']:
    for r in result['results']:
        print(r)
```

### data_query parameter ✅

Pass a `data_query` dict as a tool parameter — records arrive as a plain Python
`list` in the `data` variable before your code runs:

```python
# Tool parameter: data_query={"doctype": "Lead", "fields": ["name","status"], "filters": {"status": "Opportunity"}, "limit": 100}
# Inside code:
df = pd.DataFrame(data)   # data is already a list of dicts
print(df.head())

> Further edge cases and long examples were trimmed for token cost. Prefer tool error messages and parameter tables above; call the tool and read its response when unsure.
