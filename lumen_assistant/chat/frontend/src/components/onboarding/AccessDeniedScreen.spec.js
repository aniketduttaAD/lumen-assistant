import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";

import AccessDeniedScreen from "./AccessDeniedScreen.vue";

describe("AccessDeniedScreen", () => {
	it("tells a seated user with assistant access off what their admin must change", () => {
		const text = mount(AccessDeniedScreen, { props: { reasonCode: "lumen_disabled" } }).text();

		expect(text).toContain("Enable Lumen Chat");
		expect(text).not.toContain("not available for this account");
	});

	it("asks an admin to enable Lumen Chat when access is missing", () => {
		const text = mount(AccessDeniedScreen).text();

		expect(text).toContain("not available for this account");
	});
});
