# Workspaces

## Overview

A Workspace is a Desk landing page: headers, shortcuts, link cards, charts, number cards and custom HTML blocks. Its `content` field is a JSON list of blocks in display order; the `shortcuts`, `links`, `charts`, `number_cards` and `custom_blocks` tables hold what the blocks point to.

## Workflow

1. Read the workspace first (`get_document` on `Workspace`) and keep its existing blocks.
2. Add the target record (a Number Card, a Custom HTML Block, a shortcut row) to its table.
3. Add a block to `content` that names it, for example `{"type": "custom_block", "data": {"custom_block_name": "Open Orders", "col": 6}}` or `{"type": "shortcut", "data": {"shortcut_name": "Sales Invoice", "col": 3}}`.
4. A public workspace (`public: 1`) changes Desk for everyone with its module; a private one only for its owner. Say which before saving.

## Gotchas

- A block in `content` that names nothing in its table shows empty.
- Standard workspaces from apps are overwritten on the next migrate; make changes on a copy or through workspace customisation in Desk.
- Use `search_app_knowledge` with `kind: workspace` to see which app ships a workspace.
