import { describe, it, expect, vi, beforeEach } from "vitest";
import { setActivePinia, createPinia } from "pinia";
import { useChatStore } from "@/stores/chatStore";
import { call } from "frappe-ui";

vi.mock("@/api/client", () => ({
	api: { chat: { send: vi.fn().mockResolvedValue({}) } },
}));
vi.mock("frappe-ui", () => ({ call: vi.fn().mockResolvedValue({}) }));

/**
 * A HITL resume continues the approved turn. Search and thinking are no longer
 * composer options, so the resume must still send explicit offs. Omitting them
 * reaches Lumen Chat as absence, and absence is read as "search available".
 */
describe("chatStore.submitInterruptDecision — composer modes", () => {
	let store;

	beforeEach(() => {
		setActivePinia(createPinia());
		localStorage.clear();
		store = useChatStore();
		store.currentSessionId = "s1";
		vi.clearAllMocks();
	});

	function pauseOnAnApproval() {
		const paused = {
			role: "assistant",
			message_id: "m-1",
			blocks: [
				{
					type: "interaction",
					id: "call_1",
					status: "pending",
					interactionType: "approval",
					interrupts: [{ id: "int1" }],
				},
			],
		};
		store.messages = [paused];
		store.hasPendingInteraction = true;
		store.completeStreaming("partial", { interrupted: true, blocks: paused.blocks });
	}

	async function approve() {
		await store.submitInterruptDecision({
			blockId: "call_1",
			resolution: "approved",
			userResponse: null,
			response: "approve",
		});
		return call.mock.calls[0][1];
	}

	it("keeps web search and thinking explicitly off on resume", async () => {
		localStorage.setItem(
			"lumen_composer_modes",
			JSON.stringify({ s1: { webSearch: true, effort: "high" } })
		);
		pauseOnAnApproval();

		const payload = await approve();

		expect(payload.session_id).toBe("s1");
		expect(payload).toHaveProperty("web_search", false);
		expect(payload).toHaveProperty("reasoning_effort", "off");
		expect(payload).toHaveProperty("thinking_enabled", false);
	});
});
