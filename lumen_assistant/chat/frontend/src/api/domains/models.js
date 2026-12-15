import { baseCall, getCall } from "../_core";

export const models = {
	getAvailable: () =>
		getCall("lumen_assistant.chat.api.get_available_models"),
	// "" clears the saved choice; the server row is what every browser and the widget read.
	setSelected: (modelId) =>
		baseCall("lumen_assistant.chat.api.set_selected_model", { model_id: modelId }),
};
