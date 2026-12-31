# Privacy

Lumen Assistant runs on your Frappe/ERPNext site. Chat messages, tool results, usage logs, and uploaded files stay on that site unless an administrator connects an external model provider.

When Lumen Chat is enabled, prompts and tool results are sent to the model provider configured in **Lumen Chat Settings** (Google Gemini or OpenRouter). External MCP clients connect to your site using ERPNext authentication (`Authorization: token <api_key>:<api_secret>` or an active ERPNext session) and use their own model provider.

Lumen does not operate a hosted chat service. Site administrators control retention in **Lumen Chat Settings**.

Questions: **aniketdutta318@gmail.com** or https://github.com/aniketduttaAD/lumen-assistant/issues
