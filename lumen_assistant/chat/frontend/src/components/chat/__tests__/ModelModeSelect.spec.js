import { mount } from "@vue/test-utils";
import { describe, it, expect, beforeEach, vi } from "vitest";
import { setActivePinia, createPinia } from "pinia";

vi.mock("@/api/client", () => ({ api: { models: { setSelected: vi.fn().mockResolvedValue({}) } } }));

import ModelModeSelect from "../ModelModeSelect.vue";
import { useModelStore } from "@/stores/modelStore";

const model = (model_id) => ({ model_id, display_name: model_id, tier: "fast", tier_rank: 1, available: true });

describe("ModelModeSelect", () => {
	let store;
	beforeEach(() => {
		setActivePinia(createPinia());
		localStorage.clear();
		store = useModelStore();
		store.models = ["gemini-3.5-flash-lite", "gemini-4-hydrogen", "gemini-4-neon"].map(model);
		store.autoMode = { enabled: true, model_id: "auto" };
	});

	it("offers Auto, Fast and Deep, starting on Auto", () => {
		const wrapper = mount(ModelModeSelect);
		expect(wrapper.findAll("option").map((o) => o.text())).toEqual(["Auto", "Fast", "Deep"]);
		expect(wrapper.find("select").element.value).toBe("auto");
	});

	it("saves the picked mode", async () => {
		const wrapper = mount(ModelModeSelect);
		await wrapper.find("select").setValue("gemini-4-neon");
		expect(store.selectedModel).toBe("gemini-4-neon");
	});

	it("is not shown when there is nothing to choose", () => {
		store.models = [];
		expect(mount(ModelModeSelect).find("select").exists()).toBe(false);
	});
});
