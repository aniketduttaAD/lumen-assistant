# Answering questions about installed apps

## Overview

Use this when the user asks how an app works, where something is calculated, what a custom app does, or whether an app already does something they want to add. The answer must come from the installed code and records, cited with `path:line` or the record's name.

## Workflow

1. **Which app?** `list_installed_apps`. Custom apps are listed first.
2. **What does it add?** `get_app_overview(app)` for its DocTypes, reports, pages and routes.
3. **Find the behaviour.** `search_app_knowledge` with the business words and the field or DocType names. Narrow with `app` or `kind` (`controller`, `api`, `hooks`, `form_script`).
4. **Read the code.** System Managers: `read_app_source` on the cited file, around the cited line.
5. **Everything on one DocType.** `get_doctype_logic(doctype)` lists scripts, hooks and controller methods together.
6. **Answer with citations**: "The credit limit is checked in `erpnext/selling/doctype/customer/customer.py:412`".

## Rules

- **Never describe code you have not read.** If nothing is found, say "not found in the installed code".
- **Check before adding.** Before writing a script for a behaviour, search whether an app or an existing script already does it.
- **Index freshness.** The index lives in MariaDB (Lumen App Knowledge Entry; one Lumen App Knowledge Sync row per app with status Idle/Running/Error). After `bench migrate`, migrated apps are re-read incrementally (or custom apps only when the framework hides the migrated-app list); the daily job refreshes every app. Site customisation records update on save and during rebuild/migrate without wiping the whole record index. If a hit looks stale, a System Manager uses **Refetch Custom Apps** or **Rebuild Full Knowledge Index** in Lumen Chat Settings, or opens **Lumen App Knowledge Sync** for per-app errors.
- **Permissions.** Users without System Manager see names and summaries, not code. Do not work around that.
- **Business rules.** Entries a System Manager saves in **Lumen Knowledge** (company policy, naming rules, what a custom field means) are searched like code, as kind `lumen_knowledge`. Search it when the question is about how this company works, not how an app works. Disabled entries are not indexed.
