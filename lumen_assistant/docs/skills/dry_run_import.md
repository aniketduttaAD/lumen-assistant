# How to Use dry_run_import

## Overview

The `dry_run_import` tool checks every row of an import session's file **the way the real import would, and writes nothing**. Each row goes through ERPNext's own insert (required fields, links, duplicates and the DocType's own rules, such as "Cannot select a Group type Customer Group"), and is then rolled back. Emails and other side effects are held back.

Data Import's own preview catches only bad links, options and dates. This catches everything a real import would fail on, so the user fixes everything in one pass.

Call it once the columns are mapped (`set_column_mapping`). Then call it again with the user's `fixes`: they are saved on the session and every row is checked again.

For several files in a migration plan, pass `plan` instead of `session`: every file of the plan is checked and all the plan's questions come in one list (see **A whole migration plan**).

## Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session` | string | **Yes**, unless `plan` | The import session id: one file |
| `plan` | string | Instead of `session` | The migration plan id: every file of the plan is checked, and all its questions listed. See **A whole migration plan** |
| `answers` | list of objects | No, with `plan` only | The user's answers to the plan's questions. Each has the `id` of its question. All apply, or none. |
| `file_id` (or `file_url`) | string | No | When the session's file is just in the chat (Claude, ChatGPT): the same file on this site, uploaded in File Manager or attached in Lumen Chat. Pass its **File ID** (its name in File Manager), or its URL; not both. The user must be allowed to read it. Or the user's **corrected file** of failed rows (see **After an import**). Its columns must match the session's. The mapping is kept. A **different** file puts back the rows left out before (`notice` says so). Never send it with `fixes`. |
| `google_sheets_url` | string | No | For a session that came from a Google Sheet: the link again, when the user says they **fixed the sheet**. A fresh copy is checked; its columns must match, and the mapping is kept. Not with `file_id`, `file_url` or `fixes`. If the sheet didn't change, the session keeps its copy. |
| `fixes` | array | No | The user's fixes for the last check's groups: `{group, action, to?, reason?}`. See **Fixing the groups**. |
| `failed_rows_file` | boolean | No | `true` to get the rows still not imported (failed, or left out), with the error for each and Lumen's fix when it has one, as an Excel file to download. Nothing is checked. Send it on its own. |

## Response Format

```json
{
  "success": true,
  "session": "IMP-2026-00012",
  "status": "Dry Run Failed",
  "message": "10 rows ready, 5 would fail. Nothing was written.",
  "total_rows": 15,
  "ready": 10,
  "failed": 5,
  "excluded": 0,
  "duplicate_key": "customer_name",
  "validated_fingerprint": "3f9c…",
  "groups": [
    {
      "id": "G3fa2c1",
      "cause": "Missing link",
      "parent": "Customer",
      "field": "customer_group",
      "label": "Customer Group",
      "value": "Retial",
      "message": "Customer Group 'Retial' doesn't exist.",
      "count": 2,
      "examples": [{"row": 7, "values": {"Customer Name": "Kaveri Textiles", "Customer Group": "Retial"}}],
      "explanation": "2 rows: there is no Customer Group called 'Retial' in ERPNext.",
      "fixes": [
        {"action": "map", "closest": ["Retail"]},
        {"action": "create", "use": "create_document", "doctype": "Customer Group", "name": "Retial", "parent": "All Customer Groups"},
        {"action": "leave_out", "rows": 2}
      ]
    },
    {
      "id": "G8b01d4",
      "cause": "Rejected by ERPNext",
      "error": "ValidationError",
      "message": "Cannot select a Group type Customer Group. Please select a non-group Customer Group.",
      "count": 1,
      "examples": [{"row": 9, "values": {"Customer Name": "Metro Hardware Mart", "Customer Group": ""}}],
      "explanation": "1 row rejected by ERPNext: Cannot select a Group type Customer Group. ...",
      "fixes": [{"action": "leave_out", "rows": 1}],
      "fix_in_file": true
    }
  ],
  "previous": {"failed": 7, "fixed": 2}
}
```

- **`validated_fingerprint`** names this check (the file, mapping and fixes it was of), in 12 characters. Pass it to `start_import` as given: the import is refused when the file was mapped or checked again since.
- **Rows** are numbered as in the spreadsheet: row 1 is the header, so the first data row is row 2. When the headings were below a title row (`header_row` from `start_import_session`), rows count from the heading row.
- **`cause`** is one of: `Missing link`, `Not an allowed option`, `Wrong date format`, `Invalid value`, `Duplicate in the file`, `Already in ERPNext`, `Rejected by ERPNext` (the DocType's own rules; `error` is the exception type). Rows ERPNext refused with the same message are one group even when the message names each row's own value: the value reads as `…` in `message`, and `values` lists them (up to 20).
- **`previous`** appears on a second check: how many rows failed last time, and how many of those now pass.
- **`status`** becomes `Ready to Import` when nothing fails, else `Dry Run Failed`. Then `message` also says the file is ready, with the final count.
- **`id`** stays the same from check to check while the group's rows still fail. **`parent`** is the DocType the field is on: a child table's for its columns, e.g. `Sales Invoice Item`.
- **`masters_plan`** lists every missing master that can be created, with its parent and the rows it fixes, e.g. `{"doctype": "Customer Group", "name": "Retial", "parent": "All Customer Groups", "rows": 2, "data": {"customer_group_name": "Retial", "parent_customer_group": "All Customer Groups"}}`. Each entry's `doctype` and `data` go straight into `create_document`'s `documents` (see its **Missing masters of an import**); to change a parent, change it in `data`.
- **`explanation`** is the group's cause in plain words, and **`fixes`** the fixes that fit it (see **Fixing the groups**). `fix_in_file` means the rows must be corrected in the file.

The full per-row list is attached to the session (`validation_results`). You get only the groups and up to 3 examples each.

## Large files

A large file is checked in the background: one of more than 3,000 rows of plain records (customers, items, projects), more than 250 of a submittable DocType (an invoice, an entry), or more than 166 when they are submitted too, as an opening import's are. The reply has `"state": "running"`. Tell the user, then read the session later with `get_document` (doctype `Lumen Import Session`): `progress` shows how far it got, and `validation_summary` holds the result once `status` changes: the same reply as above, with each group's `explanation` and `fixes`, and the ready message. Examples are given as row numbers (`example_rows`), since the session keeps no values from the file. Calling the tool again while it runs only reports progress.

## Best Practices

1. **Lead with the headline** ("10 rows ready, 5 would fail"), then one line per group: its `explanation`, an example row and its fixes. Never list every failed row.
2. **Duplicates are their own groups.** "Already in ERPNext" may mean the user wants to update those records instead, so ask.
3. **After fixes,** report only what still fails, plus how many were fixed (`previous`): "Fixed. 12 rows still need attention."
4. **Nothing is imported.** Say so if the user seems to think it was.

## When it can't run

- **Not mapped yet:** map the columns first with `set_column_mapping`.
- **File only in the chat:** the rows can't be read on the site. Ask the user to upload the file in File Manager (or attach it in Lumen Chat), then call again with its `file_id`.
- **File not found or not readable:** the user can't read that file (or it doesn't exist). Both get the same message. The session's own file is checked again on every call, so a user who has lost access can't carry on.
- **No permission** to create or import the target DocType: tell the user and stop.
- **DocTypes whose side effects can't be held back** (DocType, Custom Field, Payment Request, File, Website Theme, or any the site lists): the check is refused, with the reason.
- **Importing:** a session being imported isn't checked until the import ends. After an import (**Partially Completed**, **Failed** or **Completed**), it checks only what is left: see **After an import**.

## Fixing the groups

### The card: ask everything once, in plain words

When the reply has `card`, it **is** what you ask. Show it as **ONE** `ask_user` card, nothing before it
and nothing after it until the user answers:

- The card's title is `card.title`; its description is `card.intro` and, at the end, `card.result`.
- One `single_select` per entry of `card.questions`, titled with its `title` (and `detail` under it), its
  `options` in order, each shown as `label` with `effect` after it. Pre-select the `recommended` one and
  mark it "(recommended)". Use the user's words: never "session", "mapping", "group", "link" or field names.
- Never ask the user to type a name or a value the card can offer as a choice.

The reply's `next` says the same in short: follow it. **Keep the user informed:** before you start, one line of
what you'll do ("Creating 13 fields, then 271 records, then importing 2,084 projects"), and a short line
after each step ("13 fields created"). Never run a series of calls without a word to the user.

When they answer, do what the chosen options say, in this order, without asking again:
1. Records to create, in **one** `create_document` call with `import_session`:
   - When the card has `create_all` and the user kept every "create" answer: pass
     `planned_masters` = `card.create_all.planned_masters`, with `shared` from the chosen answer of a
     `shared:` question (e.g. the customer group). It creates every planned record (an option with
     `create_planned` too), so don't send any `create` list besides.
   - Otherwise: `documents` = every chosen option's `create` records together. They are the client's own
     records (a company's departments are created for that company).
2. One `dry_run_import` with every chosen option's `fixes` together.
3. An option with `then` says what to call first (e.g. switch to new records). `custom_fields` come
   **first**: one `create_document` call per field (doctype Custom Field), **all in ONE response as parallel
   tool calls** (never one after another's approval), so the user approves them on one card ("N changes go
   live"); never in `records` or `documents`,
   which refuse a customisation. Then `set_column_mapping` for those columns, and `dry_run_import` again: records
   to create come from a check of the current mapping (one from before is refused). An option with
   `fix_in_file`: tell the user what to correct in the file and stop; they upload it again.

Then show the new check's headline in one line. If it has a `card` again, it holds only what is left.

Repeated names (`make_unique`): ERPNext allows a name only once, so the later rows can get the row's ID
(`add: "id"`, e.g. "Accenture - COVID (PMSF_0074_01)") or a number added. Offer it before leaving rows out.
A column whose values the site doesn't have and isn't needed (`drop_column`): every row is kept and the
field stays empty. Prefer it to leaving rows out. Leaving rows out is the user's choice, never yours.

### Without a card (a plan's check)

Ask every entry of `decisions` at once, in one message: one question per decision (a field and a cause, e.g. "Status: Finished, In process, Created aren't choices"), each value with its `suggested` answer first (`suggested_for_all` when one answer fits every value; `create` for planned masters, made with `planned_masters`). Then call `dry_run_import` again with every answer as `fixes` (each value's `group`), in one call: they're applied together, then the file is checked once. Use a group's `explanation` and `fixes` for detail.

| `action` | For | What it does |
|----------|-----|--------------|
| `map` | Missing link, value that isn't an allowed option | Every row with the group's value gets `to` instead. Stored as a transformation rule on the session; the file isn't changed. |
| `create` | Missing link, when the record is a simple master | **Not sent in `fixes`.** Create every missing master at once with `create_document`: `documents` from `masters_plan`, with `import_session` (one table, one approval), then call `dry_run_import` again without `fixes`: the rows that needed them now pass. Customers and suppliers are in `masters_plan` too when Selling or Buying Settings name a new one by its name: each comes with its type and the Settings' default group and territory; when an entry has `choose`, ask the user once which group (or territory) for all of them. With more than a few masters, don't list them: pass `planned_masters` with `count` (how many `masters_plan` has) and `shared` (the group or territory the user chose) instead of `documents`, and the tool creates exactly that list in one approval. Never change a Settings default for an import. A group without this fix has `cannot_create` saying why. |
| `fill` | A required value the rows leave blank, or that no column of the file has | Every row that starts a record gets `value` for that field (one HSN code for every item, say), where it is blank. A field with no column gets one added to the file's rows; the file isn't changed. A link must be an existing record, or one an earlier file of the plan creates. Only offered when the group's `fixes` has it, with the field. |
| `leave_out` | Any group | Its rows are skipped by the import and listed in its report, with the reason. |
| `make_unique` | A name repeated in the file | The later rows' name gets the row's ID (`add: "id"`) or a number (`add: "number"`) added, never a name the file or the site has. Every row is kept. |
| `drop_column` | A column whose values the site doesn't have (or aren't choices) and that isn't required | The column stays empty in every row; no row is left out. |

Any other problem (a bad date, a duplicate, a rule ERPNext enforces) is corrected in the file: tell the user which rows and what to change, then start again with the new file. The group says so with `"fix_in_file": true`.

### Many rows need customers or suppliers that aren't in ERPNext yet

A file of projects, orders or invoices often names its customers or suppliers only inside its rows.
Don't list them one by one, and don't stop at `map` or `leave_out`.

- **They are in `masters_plan`** (Selling or Buying Settings name a new one by its name): create
  them with the other missing masters, in the one table and one approval of `masters_plan`, even when
  the file also has a column of their codes. If an entry has `choose`, ask once which group (or
  territory) for all of them, with your other questions. Never ask the user to upload a separate
  customer file for them.
- **They carry `cannot_create`** (Settings name them by a series) and there are more than a few:
  take them in a second session on the same file. Before asking the user anything:

1. **Check the whole file, not the groups shown.** Open a second session on the same file and sheet
   (`start_import_session` with the same file and `sheet`) for Customer or Supplier. Map the party's
   name column, and its code column as the old ID when the file has one. Run `dry_run_import` on it.
   - Rows that repeat an earlier party come back as `Duplicate in the file`: leave them out, they are
     the same party again.

> Further edge cases and long examples were trimmed for token cost. Prefer tool error messages and parameter tables above; call the tool and read its response when unsure.
