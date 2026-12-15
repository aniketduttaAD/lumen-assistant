# How to Use client_api_reference

## Overview

`client_api_reference` lists the client-side names a script can use, read from this site's installed JavaScript, not from memory:

- `frm_methods`: the methods of a form object (`set_query`, `add_custom_button`, `set_df_property`, `refresh_field`, `set_value`, ...), read from `frappe.ui.form.Form`.
- `frm_properties`: properties scripts read, such as `doc`, `fields_dict` and `is_new`.
- `form_events`: events a form handler can define (`setup`, `onload`, `refresh`, `validate`, `before_save`, `after_save`, ...).
- `names_by_app`: `frappe.*` functions and each app's own namespaces from its `public/js`, so `my_app.utils.*` counts as known.

## Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `name` | string | No | A name or prefix: `set_query`, `frm.set_value`, `frappe.db`, `my_app.utils` |
| `limit` | integer | No | Most names per list, default 300 |

With `name`, the result has `exists`: whether anything matched.

## Best Practices

1. **Check every `frm.*` and `frappe.*` name** you plan to use before writing a Client Script, Desk page or Web Page script.
2. **A name that does not exist is a bug**, not a version difference to guess around. Use a name that exists on this site.
3. A save of JavaScript is checked against this list too: unknown names come back as `code_warnings`.
