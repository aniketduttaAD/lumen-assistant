<template>
	<!-- Access Denied (user not added by admin, or missing role) -->
	<AccessDeniedScreen v-if="registrationStatus === 'no_role'" :reason-code="accessReasonCode" />

	<!-- Feature Tour (after user setup, before first chat) -->
	<FeatureTour
		v-else-if="
			registrationStatus === 'ready' && isUserSetupComplete && !privacyConsentComplete
		"
		@complete="$emit('feature-tour-complete', $event)"
	/>

	<!-- Welcome screen for new chats -->
	<WelcomeScreen
		v-else-if="
			messages.length === 0 &&
			!isLoading &&
			registrationStatus === 'ready' &&
			isUserSetupComplete
		"
		@suggestion="(s) => $emit('suggestion', s)"
		@navigate="(r) => $emit('navigate', r)"
		@open-session="(id) => $emit('open-session', id)"
	>
		<template #composer>
			<slot name="composer" />
		</template>
	</WelcomeScreen>

	<!-- Chat interface -->
	<ChatInterface
		v-else-if="registrationStatus === 'ready' && isUserSetupComplete"
		:messages="messages"
		:is-streaming="isStreaming"
		:is-resuming="isResuming"
		@toggle-block="(mi, bi) => $emit('toggle-block', mi, bi)"
		@approve="(blockId, responses) => $emit('approve', blockId, responses)"
		@reject="(blockId, responses) => $emit('reject', blockId, responses)"
		@continue="(messageId) => $emit('continue', messageId)"
		@retry="(userMessage) => $emit('retry', userMessage)"
		@continue-turn="$emit('continue-turn')"
		@unqueue="(id) => $emit('unqueue', id)"
		@suggest="(text) => $emit('suggestion', text)"
	/>

	<!-- Loading state while checking registration -->
	<ChatLoadingState v-else-if="registrationStatus === 'checking'" />
</template>

<script setup>
import { defineAsyncComponent } from "vue";
import ChatInterface from "@/components/chat/ChatInterface.vue";
import ChatLoadingState from "@/components/chat/ChatLoadingState.vue";

// Shown at most once per user — lazy so returning users do not pay the bundle cost.
const FeatureTour = defineAsyncComponent(
	() => import("@/components/onboarding/FeatureTour.vue"),
);
const AccessDeniedScreen = defineAsyncComponent(
	() => import("@/components/onboarding/AccessDeniedScreen.vue"),
);
const WelcomeScreen = defineAsyncComponent(() => import("@/components/chat/WelcomeScreen.vue"));

defineProps({
	registrationStatus: { type: String, required: true },
	accessReasonCode: { type: String, default: null },
	isAdmin: { type: Boolean, default: false },
	isUserSetupComplete: { type: Boolean, default: false },
	privacyConsentComplete: { type: Boolean, default: false },
	messages: { type: Array, default: () => [] },
	isLoading: { type: Boolean, default: false },
	isStreaming: { type: Boolean, default: false },
	isResuming: { type: Boolean, default: false },
});

defineEmits([
		"feature-tour-complete",
	"suggestion",
	"navigate",
	"open-session",
	"toggle-block",
	"approve",
	"reject",
	"continue",
	"retry",
	"unqueue",
	"continue-turn",
]);
</script>
