# Debugging a customisation

## Overview

Use this when a form, save or report misbehaves after a customisation: "the field fills itself", "save fails with an error", "the button disappeared", "the report shows nothing".

## Workflow

1. **List what runs.** `get_doctype_logic(doctype)`: scripts, field conditions, hooks, controller code. Ask with `include_source: true` for the bodies you need.
2. **Reproduce as the user.** `test_as_user` with the user and the record shows what they may read and write; a permission rule is often the cause.
3. **Read the errors.** `recent_errors` for Error Log rows and failing scheduled jobs; when the widget is open, `browser_capture_diagnostics` for console errors and failed requests on the page.
4. **Find the cause.** Match the error's line or message to a script or a `path:line` from step 1. Read app code with `read_app_source` (System Manager).
5. **Fix the smallest thing**: switch a broken script off first if it blocks everyone, then correct it (`load_skill("server-script")`, `load_skill("client-script")`).
6. **Verify**: repeat step 2 or 3 and confirm the error is gone, then tell the user what was wrong, citing it.

## Rules

- Do not guess at causes; every claim cites a record or `path:line`.
- Never edit an app's files; fix through site records, or tell the user which app needs a change.
