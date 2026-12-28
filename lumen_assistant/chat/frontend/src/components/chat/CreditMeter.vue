<template>
	<div
		v-if="hasQuota"
		role="status"
		class="credit-meter"
		:class="toneClass"
		:title="tooltip"
		:aria-label="accessibleName"
	>
		<div class="meter-track" aria-hidden="true">
			<div class="meter-fill" :style="{ width: `${clampedPercent}%` }"></div>
		</div>
		<span class="meter-label">{{ label }}</span>
		<span v-if="scope.stale" class="meter-stale">{{ __("May be out of date") }}</span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { useCreditScope } from "@/composables/useCreditScope";
import { percentOf } from "@/utils/creditPercent";
import { __ } from "@/utils/i18n";

const scope = useCreditScope();

// An unlimited pool reports -1 and has nothing to meter.
const hasQuota = computed(() => scope.value.total > 0);

const clampedPercent = computed(() => percentOf(scope.value.used, scope.value.total));

const label = computed(() => __("{0}% used", [clampedPercent.value]));

// The name starts with the visible label (WCAG 2.5.3); the tooltip's figures stay in `title`.
const accessibleName = computed(() => __("{0}% used. Open my usage", [clampedPercent.value]));

// Amber and red mirror the widget's quota thresholds so the two surfaces
// warn at the same points.
const toneClass = computed(() => {
	if (clampedPercent.value >= 100) return "is-exhausted";
	if (clampedPercent.value >= 90) return "is-critical";
	if (clampedPercent.value >= 80) return "is-warning";
	return "";
});

// The percentage alone hides the figures, so the tooltip carries them.
const tooltip = computed(() => {
	const { used, total, unit } = scope.value;
	return unit === "usd"
		? __("${0} of ${1} spent today. Longer answers and stronger models cost more.", [
				used.toFixed(2),
				total.toFixed(2),
			])
		: __("{0} of {1} tokens used today. Longer answers and stronger models use more.", [
				formatTokens(used),
				formatTokens(total),
			]);
});

function formatTokens(value) {
	if (value >= 1000000) return `${(value / 1000000).toFixed(1)}M`;
	if (value >= 1000) return `${(value / 1000).toFixed(1)}k`;
	return String(Math.round(value));
}
</script>

<style scoped>
.credit-meter {
	display: flex;
	align-items: center;
	gap: 0.5rem;
	padding: 0.25rem 0.5rem;
	border-radius: 0.375rem;
	background: none;
	border: 0;
	font: inherit;
	color: inherit;
}

.credit-meter:hover {
	background: var(--lumen-subtle);
}

.credit-meter:focus-visible {
	outline: 2px solid var(--lumen-accent);
	outline-offset: 2px;
}

.meter-track {
	width: 48px;
	height: 4px;
	border-radius: 999px;
	background: var(--lumen-border, #e5e7eb);
	overflow: hidden;
}

.meter-fill {
	height: 100%;
	border-radius: 999px;
	background: var(--lumen-accent, #0f766e);
	transition: width 0.4s ease;
}

.meter-stale {
	font-size: 0.75rem;
	color: var(--lumen-text-muted, #6b7280);
	white-space: nowrap;
	font-style: italic;
}

.meter-label {
	font-size: 0.75rem;
	color: var(--lumen-text-muted, #6b7280);
	white-space: nowrap;
}

.is-warning .meter-fill {
	background: #f59e0b;
}

.is-critical .meter-fill,
.is-exhausted .meter-fill {
	background: #dc2626;
}

.is-critical .meter-label,
.is-exhausted .meter-label {
	color: #dc2626;
}

@media (max-width: 640px) {
	.credit-meter {
		display: none;
	}
}
</style>
