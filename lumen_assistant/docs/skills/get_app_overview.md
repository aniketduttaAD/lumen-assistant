# How to Use get_app_overview

## Overview

`get_app_overview` shows what one installed app adds to the site: its modules, the DocTypes and reports the user can read, its Desk pages, `www` routes and workspaces. For a System Manager it also lists the app's whitelisted methods (with `path:line`) and the hooks it registers.

## Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `app` | string | Yes | App name from `list_installed_apps` |

## Best Practices

1. **Use it to learn a custom app** before answering how it works.
2. A DocType or report the user cannot read is left out, so do not tell the user it does not exist; say you cannot see it.
3. `note` says when the app index is not built yet; code entries are then missing.
