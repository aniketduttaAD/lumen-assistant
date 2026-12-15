import { getCall } from "../_core";

export const quota = {
	// Today's token use against the daily limits (engine/token_manager.py).
	getStatus: () => getCall("lumen_assistant.chat.api.get_quota_status"),
};
