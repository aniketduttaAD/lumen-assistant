# How to Use get_doctype_logic

## Overview

`get_doctype_logic` shows everything that runs on one DocType, in one read: Server Scripts, Client Scripts, field conditions (`depends_on`, `mandatory_depends_on`, `read_only_depends_on`, HTML options) and `fetch_from`, Property Setters, Workflow, Notifications, Webhooks, Assignment Rules, Auto Repeat, naming, Print Formats, Web Forms and Reports. It also lists the app hooks that touch the DocType (`doc_events` for it and for `"*"`, `doctype_js`, `doctype_list_js`, `override_doctype_class`, `permission_query_conditions`, `has_permission`) and its controller methods and form script from the app index, each with `path:line`.

It changes nothing. Each kind is filtered by the user's read permission; a kind the user cannot read is named in `not_permitted`.

## Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `doctype` | string | Yes | The DocType, for example `Sales Invoice` |
| `include_source` | boolean | No | Include script and template bodies. App file bodies are returned to System Managers only |

## Reading the result

- `server_scripts`, `client_scripts`, `notifications`, ...: the records, by kind. A kind with no records is left out.
- `field_conditions`: each piece of code on the form's fields, with the record that sets it.
- `app_hooks`: dotted paths of the Python and JS the apps register for this DocType.
- `app_code`: controller classes, methods and form scripts, each with `cite` (`app/path:line`).
- `note`: says when the app index is not built yet, so app code is missing.

## Best Practices

1. **Call it before writing any script** for a DocType, so a new script does not fight one that already runs on the same event.
2. **Call it first when debugging** "why does this field change" or "why does save fail" (`load_skill("debug-customisation")`).
3. **Cite what you found** with its `path:line` or record name. Do not describe code you have not read.
