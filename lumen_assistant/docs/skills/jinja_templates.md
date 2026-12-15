# Jinja templates (Print Format, Notification, Email)

## Overview

Print Formats, Notifications, Email Templates and dynamic Web Pages are Jinja templates rendered by Frappe. Check each global and filter with `jinja_reference` first, and each field name with `get_doctype_info`.

## What a template receives

- **Print Format**: `doc` (the record), plus Frappe's globals such as `frappe.db.get_value` and `_` for translation.
- **Notification** subject and message: `doc`; its condition is a Python expression such as `doc.grand_total > 10000`.
- **Email Template**: `doc` when sent from a record.
- In Python, `frappe.render_template(template, context)` renders the same way.

## Example: an items table in a Print Format

```jinja
<h2>{{ doc.name }}</h2>
<p>{{ _("Customer") }}: {{ doc.customer_name }}</p>
<table class="table table-bordered">
	<tr><th>{{ _("Item") }}</th><th>{{ _("Qty") }}</th><th>{{ _("Amount") }}</th></tr>
	{% for row in doc.items %}
	<tr>
		<td>{{ row.item_name }}</td>
		<td>{{ row.qty }}</td>
		<td>{{ row.get_formatted("amount", doc) }}</td>
	</tr>
	{% endfor %}
</table>
<p>{{ _("Grand Total") }}: {{ doc.get_formatted("grand_total") }}</p>
```

## Checks

- Every save is parsed with the site's Jinja environment; a syntax error comes back with its line before any card shows.
- A Print Format or Notification is also rendered against the latest record of its DocType, inside a savepoint that is rolled back. A render error (an unknown field, a failing call) comes back the same way. Fix it and save again.
- Use `get_formatted` for money and dates so the user's formats apply.
