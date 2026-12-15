import { baseCall, getCall } from "../_core";

export const profile = {
	get: () => getCall("lumen_assistant.chat.api.get_profile"),

	update: (fields) =>
		baseCall("lumen_assistant.chat.api.update_profile", fields),
};
