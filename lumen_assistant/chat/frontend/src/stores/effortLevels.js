// Shared labels for routing copy and model effort metadata.
// Callers: modelStore.js, routingCopy.js. No schema writes.

export const EFFORT_LEVELS = ["off", "low", "medium", "high", "xhigh", "max"];

export const LEVEL_LABELS = {
	off: "Off",
	low: "Low",
	medium: "Medium",
	high: "High",
	xhigh: "Extra high",
	max: "Max",
};
