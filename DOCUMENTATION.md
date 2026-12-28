# Lumen Assistant documentation

Lumen Assistant is a self-hosted Frappe app. Lumen Chat lives at `/lumen` and in the Desk widget. MCP clients connect to the Lumen endpoint with OAuth or an API key as the signed-in Frappe user.

## Surfaces

- Lumen Chat: `/lumen`, `/lumen/conversations`, `/lumen/settings`
- Desk widget on Desk pages
- Lumen Settings and Lumen Chat Settings
- Lumen Pages at `/app/lumen-pages`
- MCP endpoint: `/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`

## MCP endpoint

```
https://<your-site>/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp
```

Transport is MCP StreamableHTTP. Clients discover OAuth metadata at `/.well-known/oauth-protected-resource`. Auth is a Bearer OAuth token or `token <api_key>:<api_secret>`. Tool calls run as the authenticated Frappe user. Chat-only tools are not exposed on this endpoint.

## Features

- Chat and Desk widget, with streaming replies and the Lumen mark as the AI avatar
- MCP tools, prompts, and skills for Claude, ChatGPT, Cursor, and other clients
- Document, report, workflow, and email tools inside Frappe permissions
- Custom-app knowledge index with source citations
- Approval for deletes, outbound mail, and unscoped writes
- Optional voice and OCR extras

## Setup

1. Install the app on a Frappe v15 or v16 site.
2. Open Lumen Chat Settings and add a Gemini or OpenRouter key.
3. Enable Lumen Chat in Lumen Settings.
4. Open `/lumen` or the Desk widget.
5. For an external client, copy the MCP endpoint from Lumen Settings and authorize.

Voice transcription and local OCR need the optional `voice` and `ocr` extras.

Lumen Chat uses the animated SVG mark for branding and AI reply avatars.

## Support

Open an issue at https://github.com/aniketduttaAD/lumen-assistant/issues
