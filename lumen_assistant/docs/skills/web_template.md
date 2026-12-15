# Web Templates

## Overview

A Web Template is a reusable website block (a hero, a section, a footer) with its own fields. Web Pages built with the Page Builder place blocks of these templates and fill their fields.

## Workflow

1. List existing templates: `list_documents` on `Web Template`. Standard ones come from apps and should not be edited; create a non-standard copy instead.
2. Define the block's fields in the `fields` table (label, fieldname, fieldtype).
3. Write `template` in Jinja. The block's field values are available by fieldname.

```jinja
<section class="section">
	<h2>{{ title }}</h2>
	{% if subtitle %}<p class="lead">{{ subtitle }}</p>{% endif %}
</section>
```

4. Use it from a Web Page with content type Page Builder, adding a block that names the template.

## Checks

The template is parsed with the site's Jinja environment on save; a syntax error comes back with its line before any card shows.
