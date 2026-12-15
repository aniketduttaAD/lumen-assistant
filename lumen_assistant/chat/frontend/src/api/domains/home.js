import { baseCall, getCall } from "../_core";

export const home = {
	get: () => getCall("lumen_assistant.chat.api.get_home_signals"),
	getPreferences: () => getCall("lumen_assistant.chat.api.get_home_preferences"),
	updatePreferences: (patch) => baseCall("lumen_assistant.chat.api.update_home_preferences", patch),
	saveDiscoveryState: (state) =>
		baseCall("lumen_assistant.chat.api.save_discovery_state", { state: JSON.stringify(state) }),
	hideSignal: (signalId) => baseCall("lumen_assistant.chat.api.hide_home_signal", { signal_id: signalId }),
};
