# Web Pages and app www pages

## Overview

Two ways to publish a page on the website: a **Web Page** record built in Desk, or a page file in an app's `www/` folder. Use `search_app_knowledge` with `kind: www_page` to see an app's existing routes.

## Web Page record

- `route` is the URL path; `published` makes it live.
- `content_type` picks how `main_section` (Rich Text), `main_section_md` (Markdown) or `main_section_html` (HTML) is used.
- With `dynamic_template` on, the content is rendered as Jinja (`load_skill("jinja-templates")`).
- `javascript` and `css` hold the page's own script and style. Check names with `client_api_reference`; on the website the full Desk API is not loaded.
- Check the fields this site has with `get_doctype_info` on `Web Page` before writing.

## App www page

`my_app/www/orders.html` serves `/orders`, with an optional `orders.py` next to it:

```python
import frappe

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.throw(frappe._("Log in to see your orders"), frappe.PermissionError)
    context.orders = frappe.get_list("Sales Order", fields=["name", "status"], limit_page_length=20)
```

Use `frappe.get_list`, which applies the user's permissions, never `frappe.get_all` for what a visitor sees.

## Checks

The HTML of a save is checked for unclosed tags (warnings), a dynamic template for Jinja errors, and the script for unknown names.
