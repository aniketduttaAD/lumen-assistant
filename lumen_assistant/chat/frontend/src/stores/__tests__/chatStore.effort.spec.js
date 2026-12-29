import { describe, it, expect, vi, beforeEach } from "vitest";
import { setActivePinia, createPinia } from "pinia";
import { useChatStore } from "@/stores/chatStore";
import { api } from "@/api/client";

vi.mock("@/api/client", () => ({
	api: {
		chat: {
			getMessages: vi.fn(),
			cancelStream: vi.fn().mockResolvedValue({}),
			send: vi.fn().mockResolvedValue({}),
		},
	},
}));
vi.mock("frappe-ui", () => ({ call: vi.fn().mockResolvedValue({}) }));

describe("chatStore send — thinking and web search stay off", () => {
	let store;
	beforeEach(() => {
		setActivePinia(createPinia());
		localStorage.clear();
		store = useChatStore();
		store.currentSessionId = "s1";
		vi.clearAllMocks();
	});

	const sentOptions = () => api.chat.send.mock.calls[0][6];

	it("always sends thinking off and web search off", async () => {
		localStorage.setItem(
			"lumen_composer_modes",
			JSON.stringify({ s1: { webSearch: true, effort: "high" } })
		);
		await store.sendMessage("hi", [], null, "m1");
		expect(sentOptions()).toMatchObject({
			web_search: false,
			reasoning_effort: "off",
			thinking_enabled: false,
		});
	});
});
