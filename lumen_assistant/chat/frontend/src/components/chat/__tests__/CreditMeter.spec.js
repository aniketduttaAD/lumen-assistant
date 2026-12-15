import { mount } from "@vue/test-utils";
import { describe, it, expect, beforeEach } from "vitest";
import { nextTick } from "vue";
import { setActivePinia, createPinia } from "pinia";
import CreditMeter from "../CreditMeter.vue";
import { useUserStore } from "@/stores/userStore";
import { testRouter } from "@/test-utils/router";

const mountMeter = () => mount(CreditMeter, { global: { plugins: [testRouter()] } });

const TEAM_POOL = {
	plan: "Team",
	quota_total: 350000,
	quota_used: 180000,
	quota_remaining: 170000,
	percentage_used: 51.4,
	is_unlimited: false,
};

function capped({ limit = 20000, used = 12400 } = {}) {
	return {
		monthly_credit_limit: limit,
		credits_used_this_month: used,
		has_individual_limit: true,
		team_credit_quota: TEAM_POOL.quota_total,
		team_credits_used: TEAM_POOL.quota_used,
	};
}

function pooled() {
	return {
		monthly_credit_limit: 0,
		credits_used_this_month: 4200,
		has_individual_limit: false,
		team_credit_quota: TEAM_POOL.quota_total,
		team_credits_used: TEAM_POOL.quota_used,
	};
}

describe("CreditMeter scoping", () => {
	let store;

	beforeEach(() => {
		setActivePinia(createPinia());
		store = useUserStore();
	});

	it("tracks the team pool when the member has no individual limit", () => {
		store.quotaInfo = { ...TEAM_POOL };
		store.myCreditStatus = pooled();

		const wrapper = mountMeter();

		expect(wrapper.find(".meter-label").text()).toBe("51% used");
	});

	it("falls back to the team pool before personal status has loaded", () => {
		store.quotaInfo = { ...TEAM_POOL };
		store.myCreditStatus = null;

		const wrapper = mountMeter();

		expect(wrapper.find(".meter-label").text()).toBe("51% used");
	});

	it("rounds down and holds 99 until the allowance is spent", async () => {
		store.quotaInfo = { ...TEAM_POOL, quota_total: 10000, quota_used: 8760 };
		store.myCreditStatus = pooled();
		const wrapper = mountMeter();
		expect(wrapper.find(".meter-label").text()).toBe("87% used");

		store.quotaInfo = { ...TEAM_POOL, quota_total: 10000, quota_used: 9960 };
		await nextTick();
		expect(wrapper.find(".meter-label").text()).toBe("99% used");
		expect(wrapper.find(".credit-meter").classes()).not.toContain("is-exhausted");

		store.quotaInfo = { ...TEAM_POOL, quota_total: 10000, quota_used: 10000 };
		await nextTick();
		expect(wrapper.find(".meter-label").text()).toBe("100% used");
		expect(wrapper.find(".credit-meter").classes()).toContain("is-exhausted");
	});

	it("hides entirely when neither a personal cap nor a team quota exists", () => {
		store.quotaInfo = { ...TEAM_POOL, quota_total: 0, percentage_used: 0 };
		store.myCreditStatus = pooled();

		const wrapper = mountMeter();

		expect(wrapper.find(".credit-meter").exists()).toBe(false);
	});
});

describe("CreditMeter live updates", () => {
	let store;

	beforeEach(() => {
		setActivePinia(createPinia());
		store = useUserStore();
	});

	it("keeps the team meter live for pooled members", async () => {
		store.quotaInfo = { ...TEAM_POOL };
		store.myCreditStatus = pooled();

		const wrapper = mountMeter();
		store.applyQuotaFromStream({
			quota_used: 315000,
			quota_total: 350000,
			quota_remaining: 35000,
			credits_used: 600,
		});
		await wrapper.vm.$nextTick();

		expect(wrapper.find(".meter-label").text()).toBe("90% used");
	});
});

describe("CreditMeter status", () => {
	async function mountWithRouter() {
		setActivePinia(createPinia());
		const store = useUserStore();
		store.quotaInfo = { ...TEAM_POOL, plan: "Pro", quota_total: 10000, quota_used: 2500 };
		store.myCreditStatus = pooled();
		const router = testRouter();
		router.push("/chat");
		await router.isReady();
		const wrapper = mount(CreditMeter, { global: { plugins: [router] } });
		return { wrapper, router };
	}

	it("is a read-only status that keeps the tooltip as its title", async () => {
		const { wrapper } = await mountWithRouter();
		const tip = "2.5k of 10.0k tokens used today. Longer answers and stronger models use more.";
		expect(wrapper.element.tagName).toBe("DIV");
		expect(wrapper.attributes("role")).toBe("status");
		expect(wrapper.attributes("title")).toBe(tip);
	});

	it("shows no out-of-date note for a fresh figure", async () => {
		useUserStore().myCreditStatus = capped();
		const wrapper = mountMeter();
		await nextTick();
		expect(wrapper.text()).not.toContain("May be out of date");
	});
});
