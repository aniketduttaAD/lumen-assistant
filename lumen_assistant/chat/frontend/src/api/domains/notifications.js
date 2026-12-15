import { baseCall, getCall } from "../_core";

export const notifications = {
	get: () =>
		getCall(
			"lumen_assistant.chat.api.notifications.get_notifications"
		),

	dismiss: (notificationId) =>
		baseCall(
			"lumen_assistant.chat.api.notifications.dismiss_notification",
			{
				notification_id: notificationId,
			}
		),
};
