import {
	DAILY_KEY,
	QUOTA_KEY,
	cycleStart,
	localDate,
	pickAnnouncement,
	quotaThreshold,
	storage,
} from "@/components/spotlight/spotlightRules";
import { getHost } from "../host/index.js";

const SURLumenE = "widget";

async function call(method) {
	try {
		const r = await getHost().call(method, {}, "GET");
		return r && r.message;
	} catch {
		return null;
	}
}

// The launcher shows a dot only for users who could act on it, as the old widget did:
// seated, registered, and past privacy consent.
async function isFullySetUp(access) {
	if (!access.can_use) return false;
	if (!(access.preferences && access.preferences.privacy_consent_complete)) return false;
	const auth = await call("lumen_assistant.chat.api.auth.get_user_auth_status");
	return !!(auth && auth.success && auth.ready);
}

/** Same decision as the panel's spotlight card: a due quota moment, else an unseen announcement today. */
export async function refreshSpotlightDot(view, access) {
	if (!(await isFullySetUp(access))) return view.setDot(false);

	const user = getHost().user() || "";

	const quota = await call("lumen_assistant.chat.api.get_quota_status");
	if (quota && quota.success && quota.is_admin) {
		const threshold = quotaThreshold(quota);
		if (threshold && !storage.get(QUOTA_KEY(user, cycleStart(quota), threshold))) {
			return view.setDot(true);
		}
	}

	if (access.status !== "ready") return view.setDot(false);

	const notifications = await call("lumen_assistant.chat.api.notifications.get_notifications");
	const announcement = pickAnnouncement(notifications && notifications.notifications);
	const shownToday = storage.get(DAILY_KEY(user, SURLumenE)) === localDate();
	view.setDot(!!announcement && !shownToday);
}
