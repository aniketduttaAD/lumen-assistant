import { getCall } from "../_core";

export const capabilities = {
	get: () => getCall("lumen_assistant.chat.api.get_capabilities"),
};
