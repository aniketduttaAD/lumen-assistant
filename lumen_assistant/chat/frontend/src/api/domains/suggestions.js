import { getCall } from "../_core";

export const suggestions = {
	get: (context = {}) =>
		getCall("lumen_assistant.chat.api.get_suggested_prompts", {
			context: JSON.stringify(context),
		}),
};
