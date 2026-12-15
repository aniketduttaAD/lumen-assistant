import { describe, it, expect } from "vitest";
import { shallowMount } from "@vue/test-utils";
import ChartRenderer from "../ChartRenderer.vue";

describe("ChartRenderer shapes", () => {
	it("draws the Chart.js labels/datasets shape instead of reporting missing data", () => {
		const config = { type: "bar", labels: ["a", "b"], datasets: [{ label: "Amt", data: [1, 2] }] };
		const wrapper = shallowMount(ChartRenderer, { props: { config } });
		expect(wrapper.text()).not.toMatch(/Missing|Unsupported|Failed/);
	});
});
