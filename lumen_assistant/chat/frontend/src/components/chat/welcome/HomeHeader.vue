<template>
	<header class="hh">
		<template v-if="firstRun">
			<h1 class="hh-greeting">{{ __("Welcome, {0}.", [displayName]) }}</h1>
			<p class="hh-sub">{{ __("What would you like to know or do?") }}</p>
		</template>
		<template v-else>
			<h1 class="hh-greeting">{{ greetingLine }}</h1>
			<p class="hh-sub">{{ __("What would you like to know or do?") }}</p>
		</template>
	</header>
</template>

<script setup>
import { __ } from "@/utils/i18n";

defineProps({
	greetingLine: { type: String, required: true },
	displayName: { type: String, required: true },
	lensLabel: { type: String, default: "" },
	company: { type: String, default: "" },
	firstRun: { type: Boolean, default: false },
});
</script>

<style scoped>
.hh {
	display: flex;
	flex-direction: column;
	align-items: center;
	text-align: center;
	gap: 8px;
	padding: 8px 12px 4px;
}
.hh-greeting {
	margin: 0;
	font-family: var(--lumen-font-display);
	font-size: 36px;
	font-weight: 500;
	line-height: 1.15;
	letter-spacing: -0.02em;
	text-wrap: balance;
	color: var(--lumen-text);
}
.hh-sub {
	margin: 0;
	font-size: 15px;
	line-height: 1.4;
	color: var(--lumen-text-secondary);
}
@media (max-width: 719px) {
	.hh-greeting { font-size: 28px; }
}
</style>
