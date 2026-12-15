import { baseCall, getCall } from "../_core";

export const privacy = {
	exportData: () =>
		getCall("lumen_assistant.chat.api.privacy.export_my_data"),

	eraseData: (password) =>
		baseCall("lumen_assistant.chat.api.privacy.erase_my_data", {
			password,
		}),

	restrictProcessing: (restrict = true) =>
		baseCall(
			"lumen_assistant.chat.api.privacy.restrict_my_processing",
			{
				restrict,
			}
		),

	updateConsent: (consentType, granted = true) =>
		baseCall(
			"lumen_assistant.chat.api.privacy.update_my_consent",
			{
				consent_type: consentType,
				granted,
			}
		),

	getConfig: () =>
		getCall(
			"lumen_assistant.chat.api.privacy.get_privacy_config"
		),

	updateConfig: (config) =>
		baseCall(
			"lumen_assistant.chat.api.privacy.update_privacy_config",
			{
				config: JSON.stringify(config),
			}
		),

	confirmMemoryConsent: (keep) =>
		baseCall(
			"lumen_assistant.chat.api.privacy.confirm_memory_consent",
			{
				keep,
			}
		),

	saveInitialConsent: (memoryConsent) =>
		baseCall(
			"lumen_assistant.chat.api.privacy.save_initial_consent",
			{
				memory_consent: memoryConsent,
			}
		),
};
