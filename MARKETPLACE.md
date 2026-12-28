# Marketplace listing

## Summary

Chat with your ERPNext site from Desk or MCP clients, inside each user's permissions.

## Long description

Lumen Assistant adds Lumen Chat and an MCP server to a Frappe site. People ask questions, run reports, and prepare document changes from `/lumen` or the Desk widget. External clients such as Claude, ChatGPT, and Cursor connect to `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp` as the signed-in user.

Tools follow Frappe permissions. Read-only mode blocks writes. Deletes, outbound email, and unscoped writes ask for confirmation. An app-knowledge index answers questions about installed custom apps and can cite source paths.

Voice and OCR are optional extras. The app is self-hosted: there is no separate hosted chat service.

## Links

- Documentation: DOCUMENTATION.md
- Privacy: PRIVACY.md
- Terms: TERMS.md
- Logo: lumen_assistant/public/images/lumen-icon.png
- MCP endpoint: /api/method/lumen_assistant.api.lumen_endpoint.handle_mcp
- Support: https://github.com/aniketduttaAD/lumen-assistant/issues
