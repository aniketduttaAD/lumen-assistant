<template>
	<div
		ref="appRootRef"
		:class="{ dark: isDark }"
		:data-theme="effectiveTheme"
		class="app-root flex flex-col bg-lumen-bg text-lumen-text transition-colors duration-200"
	>
		<!-- Show loading while checking auth -->
		<div v-if="isCheckingAuth" class="auth-loading">
			<LumenMark :size="48" />
			<p class="loading-text">Loading...</p>
		</div>

		<!-- Show app when authenticated -->
		<template v-else>
			<NotificationHost />
			<div class="app-route">
				<router-view />
			</div>
		</template>

		<!-- Global toast notifications (success/error/info from useToast()) -->
		<ToastContainer />

		<!-- Global tour modal — opens via tourStore.open() from anywhere -->
		<TourPlayer />
		<SpotlightHost />
		<MemoryConsentPrompt />
	</div>
</template>

<script setup>
import { ref, onMounted, watch } from "vue";
import { useRouter } from "vue-router";
import { useVisualViewportFrame } from "@/composables/useVisualViewportFrame";
import { useThemeStore } from "@/stores/themeStore";
import { useUserStore } from "@/stores/userStore";
import { useTourStore } from "@/stores/tourStore";
import { useDiscoveryStore } from "@/stores/discoveryStore";
import { useChatStore } from "@/stores/chatStore";
import { useApprovalAttention } from "@/composables/useApprovalAttention";
import { storeToRefs } from "pinia";
import LumenMark from "@/components/common/LumenMark.vue";
import ToastContainer from "@/components/ui/ToastContainer.vue";
import TourPlayer from "@/components/onboarding/TourPlayer.vue";
import SpotlightHost from "@/components/spotlight/SpotlightHost.vue";
import MemoryConsentPrompt from "@/components/privacy/MemoryConsentPrompt.vue";
import NotificationHost from "@/components/notifications/NotificationHost.vue";

const router = useRouter();
const themeStore = useThemeStore();
const userStore = useUserStore();
const tourStore = useTourStore();
const { isDark, effectiveTheme } = storeToRefs(themeStore);

// Flashes the tab title while an approval waits and the tab is hidden.
useApprovalAttention(useChatStore());

const appRootRef = ref(null);
useVisualViewportFrame(appRootRef);

const isCheckingAuth = ref(true);
onMounted(async () => {
	themeStore.initThemeWatcher();

	// Check authentication
	await userStore.init();

	// If user is Guest, redirect to login
	if (!userStore.user || userStore.user === "Guest") {
		// Redirect to Frappe login page with return URL
		const currentUrl = window.location.pathname + window.location.search;
		window.location.href = `/login?redirect-to=${encodeURIComponent(currentUrl)}`;
		return;
	}

	// The Your Lumen ring starts once the user can chat (also after onboarding finishes).
	const discovery = useDiscoveryStore();
	watch(
		() => userStore.registrationStatus,
		(status) => status === "ready" && discovery.init(),
		{ immediate: true }
	);

	isCheckingAuth.value = false;

	// Opening Knowledge, Agents or Pages once clears that feature's "new" dot.
	discovery.markRoute(router.currentRoute.value.path);
	router.afterEach((to) => discovery.markRoute(to.path));

	// Auto-play the reel for returning users on a new tour version.
	// First-time users hit the inline onboarding wizard instead.
	tourStore.init();
});
</script>

<style scoped>
/* Pin the shell to the visible viewport. Nested route roots must fill this
   box (`height: 100%`) instead of using 100vh — on phones 100vh is taller
   than the visual viewport, so the composer sat below the fold. */
.app-root {
	position: fixed;
	inset: 0;
	box-sizing: border-box;
	width: 100%;
	/* svh = visible area with browser chrome showing. dvh/vh are taller on
	   phones, which hid the composer toolbar (attach, voice) below the fold. */
	height: 100%;
	height: -webkit-fill-available;
	height: 100svh;
	max-height: 100svh;
	min-height: 0;
	overflow: hidden;
	padding-bottom: env(safe-area-inset-bottom, 0px);
}
/* The keyboard covers the home indicator, so its inset is dead space while typing. */
@media (max-width: 640px) {
	:global(html.lumen-composer-focused .app-root) {
		padding-bottom: 0;
	}
}
.app-route {
	flex: 1;
	min-height: 0;
	overflow: hidden;
	display: flex;
	flex-direction: column;
}
.app-route > * {
	flex: 1;
	min-height: 0;
	height: 100%;
}

.auth-loading {
	display: flex;
	flex-direction: column;
	align-items: center;
	justify-content: center;
	height: 100%;
	gap: 1.5rem;
}

.loading-text {
	font-size: 0.875rem;
	color: var(--lumen-text-muted);
}

</style>
