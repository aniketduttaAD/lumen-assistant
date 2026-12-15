# How to Use jinja_reference

## Overview

`jinja_reference` lists the globals and filters a Jinja template on this site can use, read from the site's own Jinja environment (`frappe.get_jenv()`): Frappe's names plus every app's `jinja` hook. Use it before writing a Print Format, Notification, Email Template, Web Page or Web Template.

## Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `name` | string | No | A name or prefix, for example `frappe.utils` or `format_value` |
| `limit` | integer | No | Most names per list, default 300 |

## Reading the result

- `globals`: dotted names such as `frappe.db.get_value` or an app's own method.
- `filters`: Jinja filters such as `round` or `json`.
- `exists`: with `name`, whether anything matched.
- `rules`: what a template receives and may not do.

## Best Practices

1. **Check each global you call** in a template. A missing name fails when the template renders, often only on the printed copy.
2. A save is checked too: a template that does not parse, or a Print Format or Notification that fails to render against the latest record, is refused with the error before any card shows.
