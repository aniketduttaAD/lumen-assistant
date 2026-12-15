import { baseCall, getCall } from "../_core";

export const support = {
	getEnvironment: () =>
		getCall("lumen_assistant.chat.api.support.get_environment"),

	// Feedback is a rating and a comment. It carries no conversation reference:
	// the form never asked, so volunteering one would be undisclosed collection.
	submitFeedback: ({ rating, comment, category, environment }) =>
		baseCall("lumen_assistant.chat.api.support.submit_feedback", {
			rating,
			comment,
			category,
			environment: environment ? JSON.stringify(environment) : null,
		}),

	listMyFeedback: () =>
		baseCall("lumen_assistant.chat.api.support.list_my_feedback"),
};
