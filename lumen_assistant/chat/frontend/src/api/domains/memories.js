import { baseCall, getCall } from "../_core";

export const memories = {
	list: (memoryType = null, limit = 50, offset = 0, project = null) =>
		getCall("lumen_assistant.chat.api.list_memories", {
			memory_type: memoryType,
			limit,
			offset,
			...(project ? { project } : {}),
		}),

	delete: (memoryId) =>
		baseCall("lumen_assistant.chat.api.delete_memory", {
			memory_id: memoryId,
		}),

	update: (memoryId, content) =>
		baseCall("lumen_assistant.chat.api.update_memory", {
			memory_id: memoryId,
			content,
		}),

	clearProject: (project) =>
		baseCall("lumen_assistant.chat.api.memories.clear_project_memories", {
			project,
		}),

	deleteAll: () =>
		baseCall("lumen_assistant.chat.api.delete_all_memories"),

	getStats: () =>
		getCall("lumen_assistant.chat.api.get_memory_stats"),

	getSummary: (force = false) => {
		const params = {};
		if (force) params.force = true;
		return getCall(
			"lumen_assistant.chat.api.memories.get_memory_summary",
			params
		);
	},
};
