import { baseCall, getCall } from "../_core";

export const templates = {
	getAll: () =>
		getCall("lumen_assistant.chat.api.get_prompt_templates"),

	updatePinned: (pinnedTemplates) =>
		baseCall("lumen_assistant.chat.api.update_pinned_templates", {
			pinned_templates: JSON.stringify(pinnedTemplates),
		}),

	getRendered: (promptName, args = {}) =>
		getCall("lumen_assistant.chat.api.get_rendered_prompt", {
			prompt_name: promptName,
			arguments: JSON.stringify(args),
		}),
};
