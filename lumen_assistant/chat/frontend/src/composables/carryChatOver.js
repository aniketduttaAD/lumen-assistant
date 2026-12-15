import { api } from "@/api/client";
import { logger } from "@/utils/logger";
import { useToast } from "@/composables/useToast";
import { __ } from "@/utils/i18n";

/** Start a new chat from a summary of this one and open it with ``open(sessionId)``. */
export async function carryChatOver(sessionId, open) {
	try {
		const result = await api.chat.continueInNewChat(sessionId);
		if (result?.success && result.session_id) {
			await open(result.session_id);
			return true;
		}
		useToast().showError(result?.error || __("Something went wrong"));
	} catch (err) {
		logger.error("Could not continue in a new chat:", err);
		useToast().showError(err?.message || __("Something went wrong"));
	}
	return false;
}
