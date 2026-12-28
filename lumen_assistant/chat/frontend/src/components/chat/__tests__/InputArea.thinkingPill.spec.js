import { describe, it, expect, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { setActivePinia, createPinia } from "pinia";
import InputArea from "../InputArea.vue";
import { useModelStore } from "@/stores/modelStore";
import { useComposerModesStore } from "@/stores/composerModesStore";
import { useChatStore } from "@/stores/chatStore";

const REASONER = {
	model_id: "m1",
	tier: "standard",
	thinking_effective: true,
	reasoning_levels: ["off", "low", "high"],
};
const PLAIN = { model_id: "m2", tier: "standard", thinking_effective: false, reasoning_levels: ["off"] };

function mountArea() {
	return mount(InputArea, {
		global: { stubs: { MicButton: true, SlashMenu: true, AttachedFilePreview: true } },
	});
}

async function openComposerOptions(wrapper) {
	await wrapper.find('button[aria-label="Composer options"]').trigger("click");
}

function thinkingState(wrapper) {
	return wrapper.find("[data-thinking-trigger] .menu-state").text();
}

describe("InputArea thinking pill", () => {
	let modes;
	let models;

	beforeEach(() => {
		localStorage.clear();
		setActivePinia(createPinia());
		modes = useComposerModesStore();
		models = useModelStore();
		modes.setEffort(useChatStore().currentSessionId, "high");
	});

	it("shows a plain label while the model list is still loading", async () => {
		models.models = [];
		const wrapper = mountArea();
		await openComposerOptions(wrapper);
		expect(thinkingState(wrapper)).toBe("");
	});

	it("names the level on a model that thinks", async () => {
		models.models = [REASONER];
		models.selectedModel = "m1";
		const wrapper = mountArea();
		await openComposerOptions(wrapper);
		expect(thinkingState(wrapper)).toBe("High");
	});

	it("shows a plain label when the model cannot think", async () => {
		models.models = [PLAIN];
		models.selectedModel = "m2";
		const wrapper = mountArea();
		await openComposerOptions(wrapper);
		expect(wrapper.find("[data-thinking-trigger]").attributes("disabled")).toBeDefined();
	});
});
