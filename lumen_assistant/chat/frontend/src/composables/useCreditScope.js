import { computed } from "vue";
import { useUserStore } from "@/stores/userStore";

/** The daily token allowance that governs the current user (total -1 means unlimited). */
export function useCreditScope() {
	const userStore = useUserStore();
	return computed(() => {
		const quota = userStore.quotaInfo;
		return {
			isPersonal: false,
			total: Number(quota?.quota_total) || 0,
			unit: quota?.quota_unit || "tokens",
			used: Number(quota?.quota_used) || 0,
			stale: false,
		};
	});
}
