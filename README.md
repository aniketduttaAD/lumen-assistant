# Lumen Assistant

**Lumen Assistant** is an AI-powered ERP assistant for the **Frappe Framework** and **ERPNext**. It provides:
- **Lumen Chat**: an in-site chat workspace (`/lumen`) and a Desk floating widget (plus optional embedding in Frappe Helpdesk, Insights, and CRM).
- **MCP Server**: a StreamableHTTP Model Context Protocol endpoint (`/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp`) for external clients (Claude, Cursor, etc.) using **ERPNext's default authentication** (`Authorization: token <api_key>:<api_secret>` or an active ERPNext session).
- **Custom Apps & Knowledge Base**: a MariaDB `FULLTEXT` + AST code/metadata index of all installed apps and Desk customisations, with zero external vector databases.

Every tool call runs strictly inside the signed-in user's Frappe permissions, with configurable write governance and approval prompts.

---

## Requirements

- **Frappe / ERPNext**: v15 or v16+
- **Python**: `>=3.10`
- **Node.js**: `>=22.12` (required by Vite 8 during `bench build`)
- **Database**: MariaDB / InnoDB (for `FULLTEXT` app-knowledge search; falls back to `LIKE` on other DBs)
- **LLM API Key** (at least one):
  - **Google Gemini API Key** (`Lumen Chat Settings → gemini_api_key`), or
  - **OpenRouter API Key** (`Lumen Chat Settings → openrouter_api_key`, default model `@preset/lumen`)

---

## Installation

### Frappe Bench (Self-Hosted)

```bash
bench get-app https://github.com/aniketduttaAD/lumen-assistant.git
bench --site <your-site> install-app lumen_assistant
bench --site <your-site> migrate
bench build --app lumen_assistant
```

### Frappe Cloud

1. Add `https://github.com/aniketduttaAD/lumen-assistant.git` as a custom app on your Frappe Cloud bench (ensure the bench uses **Node >=22.12** for `bench build`).
2. Install `lumen_assistant` on your site and run migrate.
3. Shared Frappe Cloud sites without a dedicated `lumen_relay` worker automatically fall back to the in-process relay pool.

---

## Quick Setup & Keys

1. **Add an LLM Key**:
   - Open **Desk → Lumen Chat Settings**.
   - Enter your **Gemini API Key** or **OpenRouter API Key** (and optionally set a backup key or daily user/site token/cost limits).
   - Keep **Classic Token Mode** unchecked so tier routing (`FAST` / `WORK` / `DEEP`) and lean tool loading remain active.
2. **Assign User Roles**:
   - Give users the **Lumen User** role (chat + read/write within their own Frappe permissions) or **Lumen Admin** role (manage plugins, tools, skills, and prompts).
3. **Build Custom App Knowledge Index**:
   - In **Lumen Chat Settings**, click **Refetch Custom Apps** (or **Rebuild Full Knowledge Index**).
   - Check **Knowledge Index Status** for the last-sync timestamp and entry count.
4. **Start Chatting**:
   - Open `/lumen` in your browser or click the **Lumen** widget in the bottom-right corner of Desk.
5. **Connect External MCP Clients (Optional)**:
   - Open **Desk → Lumen Settings** and copy the **MCP Endpoint URL**.
   - Authenticate using standard ERPNext API credentials: `Authorization: token <api_key>:<api_secret>` (generated from **User → API Access**).

---

## In-App Help & Support

- Open **Desk → Lumen FAQ** (or click **FAQs & Help** inside **Lumen Settings** / **Lumen Chat Settings**) for searchable setup steps, troubleshooting, and configuration answers.
- Support & inquiries: **aniketdutta318@gmail.com**
- Issues: https://github.com/aniketduttaAD/lumen-assistant/issues
- License: `AGPL-3.0-or-later`
