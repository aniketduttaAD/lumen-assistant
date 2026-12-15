import { getCall } from "../_core";

export const user = {
	getCurrent: () => getCall("lumen_assistant.chat.api.can_use_lumen"),

	getAuthStatus: () => getCall("lumen_assistant.chat.api.get_user_auth_status"),
};
