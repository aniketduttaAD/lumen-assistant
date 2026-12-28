# Custom HTML Blocks

## Overview

A Custom HTML Block is a piece of HTML, CSS and JavaScript placed on a Desk workspace. Its fields are `html`, `style` and `script`; `private` keeps it to its owner. The block renders inside its own root element, so the script finds its elements through `root_element`, not `document`.

## Example

```html
<div class="open-orders">
	<h4>Open orders</h4>
	<ul class="orders"></ul>
</div>
```

```js
frappe.db.get_list("Sales Order", { filters: { status: "To Deliver and Bill" }, fields: ["name", "customer"], limit: 5 }).then((rows) => {
	const list = root_element.querySelector(".orders");
	list.innerHTML = rows.map((r) => `<li>${frappe.utils.escape_html(r.name)}: ${frappe.utils.escape_html(r.customer)}</li>`).join("");
});
```

## Workflow

1. Create the block, then add it to a workspace (`load_skill("workspace")`).
2. Escape any value from a record before putting it into HTML.
3. Data reads go through `frappe.db.get_list` or `frappe.call`, which apply the viewer's permissions.

## Checks

The HTML is checked for unclosed tags, the script for unknown names, and the card refuses a script that does not parse.
