<template>
	<div v-if="message.budgetReached" class="credit-notice budget-notice">
		<svg class="credit-notice-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
			<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
				d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
		</svg>
		<span>{{ budgetText }}</span>
		<button v-if="isLatest" class="credit-notice-btn continue-btn" @click="$emit('continue-turn')">
			{{ __("Continue") }}
		</button>
	</div>
	<div v-if="message.chatCostWarning && isLatest" class="credit-notice">
		<span>{{ __("This chat is getting expensive.") }}</span>
		<button type="button" class="credit-notice-btn" @click="$emit('new-chat-with-summary')">
			{{ __("Start a new chat with a summary") }}
		</button>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { __ } from "@/utils/i18n";

const props = defineProps({
	message: { type: Object, required: true },
	isLatest: { type: Boolean, default: false },
});

defineEmits(["continue-turn", "new-chat-with-summary"]);

const BUDGET_TEXTS = {
	turn_cost: () => __("This answer reached its cost limit."),
	limit_turns: () => __("This answer reached its step limit."),
	limit_total_tokens: () => __("This answer reached its length limit."),
	limit_output_tokens: () => __("This answer reached its length limit."),
};

const budgetText = computed(() =>
	(BUDGET_TEXTS[props.message.budgetStopReason] || (() => __("This answer was stopped at a limit.")))()
);
</script>

<style scoped>
.credit-notice {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	margin-top: 0.75rem;
	padding: 0.5rem 0.75rem;
	background-color: var(--lumen-gold-soft);
	border: 1px solid var(--lumen-gold-soft);
	border-radius: 0.5rem;
	font-size: 0.8125rem;
	color: var(--lumen-text-secondary);
	line-height: 1.4;
}

.credit-notice-icon {
	flex-shrink: 0;
	width: 1rem;
	height: 1rem;
	color: var(--lumen-warning);
}

.credit-notice-btn {
	margin-left: auto;
	flex-shrink: 0;
	padding: 0.3rem 0.75rem;
	background-color: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 0.375rem;
	font-size: 0.8125rem;
	font-weight: 500;
	color: var(--lumen-text);
	cursor: pointer;
	transition: all 0.15s ease;
}

.credit-notice-btn:hover {
	background-color: var(--lumen-subtle);
	border-color: var(--lumen-text-muted);
}
</style>
