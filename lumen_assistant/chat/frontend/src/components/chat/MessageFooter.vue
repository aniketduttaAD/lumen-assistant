<template>
	<!-- Message footer: timestamp + routing chip + credits -->
	<div
		v-if="showTimestamps || showRouting || tokenChip"
		class="message-footer"
	>
		<span v-if="showTimestamps && message.timestamp" class="message-timestamp">{{ formattedTime }}</span>
		<span v-if="tokenChip" class="message-token-chip" :title="tokenChipTitle">{{ tokenChip }}</span>
		<button
			v-if="chipText"
			ref="routingTrigger"
			type="button"
			class="message-routing-chip"
			:title="routingLine"
			:aria-expanded="String(routingOpen)"
			aria-haspopup="true"
			@click="routingOpen = !routingOpen"
		>{{ chipText }}</button>
		<button
			v-if="creditsIsDoor"
			ref="routingTrigger"
			type="button"
			class="message-credits message-credits-door"
			:title="creditsDoorTitle"
			:aria-expanded="String(routingOpen)"
			aria-haspopup="true"
			@click="routingOpen = !routingOpen"
		>{{ creditsLabel }}</button>
	</div>
	<p v-if="taskModelChangeLine" class="message-task-model-change">{{ taskModelChangeLine }}</p>
	<RoutingPanel
		v-if="showRouting && routingOpen"
		:receipt="message.routing"
		:model-name="routingModelName"
		@close="closeRouting"
	/>
</template>

<script setup>
import { computed, ref } from "vue";
import { usePreferences } from "@/composables/usePreferences";
import { useModelStore } from "@/stores/modelStore";
import RoutingPanel from "./RoutingPanel.vue";
import {
	CHIP_DEFAULT,
	creditsLabel as formatCredits,
	tokenUsageChip,
	hasRouting,
	routingChipLabel,
	routingHeadline,
	taskModelChangedText,
} from "./routingCopy.js";

const props = defineProps({
	message: { type: Object, required: true },
	isUser: { type: Boolean, default: false },
});

const { preferences } = usePreferences();
const modelStore = useModelStore();

const showTimestamps = computed(() => preferences.showTimestamps);
const routingOpen = ref(false);
const taskModelChangeLine = computed(() =>
	props.message.taskModelChange ? taskModelChangedText(props.message.taskModelChange.reason) : ""
);
const routingTrigger = ref(null);

// The guard stays `!isUser && ...`: get_session_messages returns the routing
// column for every row in the session regardless of role, so a bare
// `|| message.routing` would render the assistant footer on user bubbles.
const showRouting = computed(
	() =>
		!props.isUser && preferences.showRoutingChip && hasRouting(props.message)
);
const routingModelName = computed(() =>
	modelStore.modelDisplayName(props.message.routing?.selected_model)
);

// L0 is exception-only, so an ordinary turn leaves the footer the shape it had
// before auto mode: time and credits. The credits figure is then the door to
// the panel — "why did this cost that?" is the question the panel answers, so
// it needs no chip of its own, and one door beats two.
const chipText = computed(() => {
	if (!showRouting.value) return "";
	return (
		routingChipLabel(props.message.routing) ||
		(props.message.credits_used ? "" : CHIP_DEFAULT)
	);
});
const creditsIsDoor = computed(
	() =>
		showRouting.value &&
		!chipText.value &&
		Boolean(props.message.credits_used)
);
const routingLine = computed(() =>
	routingHeadline(
		props.message.routing,
		routingModelName.value,
		modelStore.modelDisplayName(props.message.routing?.fallback_from)
	)
);

function closeRouting() {
	routingOpen.value = false;
	// Focus returns to the control that opened it, not to the document.
	routingTrigger.value?.focus();
}

const formattedTime = computed(() => {
	if (!props.message.timestamp) return "";
	const date = new Date(props.message.timestamp);
	const now = new Date();
	const diffMs = now - date;
	const diffMin = Math.floor(diffMs / 60000);

	if (diffMin < 1) return "Just now";
	if (diffMin < 60) return `${diffMin}m ago`;

	const diffHours = Math.floor(diffMin / 60);
	if (diffHours < 24 && date.getDate() === now.getDate()) {
		return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
	}

	return date.toLocaleDateString([], {
		month: "short",
		day: "numeric",
		hour: "numeric",
		minute: "2-digit",
	});
});

const creditsLabel = computed(() => formatCredits(props.message.credits_used));

const tokenChip = computed(() => (props.isUser ? "" : tokenUsageChip(props.message)));
const tokenChipTitle = computed(() =>
	props.message.is_estimate
		? "Estimated token usage for this turn (provider did not report final counts)."
		: "Token usage for this turn."
);

const creditsTooltip = computed(() => {
	// The display name, never the raw id: `claude-sonnet-4-5-20250929` is a
	// build stamp, and a member reading a bill has no use for it.
	const model = modelStore.modelDisplayName(props.message.model);
	return model
		? `Model cost of this turn, at ${model}'s list price.`
		: "Model cost of this turn, at list price.";
});

// The door names no model at all — the panel it opens does that properly, and
// a tooltip is not the place to introduce a codename nobody asked for.
const creditsDoorTitle = computed(
	() => "Model cost of this turn. Click to see how it ran."
);
</script>

<style scoped>
.message-task-model-change {
	margin: 0.25rem 0 0;
	font-size: 0.75rem;
	color: var(--lumen-text-muted);
}

.message-footer {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	margin-top: 0.25rem;
	font-size: 0.7rem;
	color: var(--lumen-text-muted);
	opacity: 0.8;
}

.message-token-chip {
	font-variant-numeric: tabular-nums;
	font-family: var(--lumen-font-mono);
}

.message-timestamp {
	font-variant-numeric: tabular-nums;
	font-family: var(--lumen-font-mono);
}

/* Two doors to the same panel, never both at once: the chip when something
   worth naming happened, otherwise the credits figure itself. */
.message-routing-chip,
.message-credits-door {
	padding: 0;
	background: none;
	border: none;
	font: inherit;
	color: inherit;
	cursor: pointer;
}

.message-routing-chip:hover,
.message-credits-door:hover {
	color: var(--lumen-text-secondary);
	text-decoration: underline dotted;
}

.message-routing-chip:focus-visible,
.message-credits-door:focus-visible {
	outline: 1px solid var(--lumen-accent);
	outline-offset: 2px;
	border-radius: var(--lumen-radius-sm);
}

/* The footer is a middot-separated list; every item after the first gets one. */
.message-footer > * + *::before {
	content: "\00b7";
	margin-right: 0.5rem;
}
</style>
