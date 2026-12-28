<template>
	<svg
		class="vector-icon"
		:data-motion="motion || undefined"
		:width="size"
		:height="size"
		viewBox="0 0 24 24"
		fill="none"
		stroke="currentColor"
		stroke-width="2"
		stroke-linecap="round"
		stroke-linejoin="round"
		aria-hidden="true"
	>
		<path v-for="d in paths" :key="d" :d="d" />
	</svg>
</template>

<script setup>
import { computed } from "vue";
import { ICON_PATHS } from "@/utils/vectorIcons";

const props = defineProps({
	name: { type: String, required: true },
	size: { type: Number, default: 16 },
	motion: { type: String, default: "" },
});

const paths = computed(() => ICON_PATHS[props.name] || ICON_PATHS.circle);
</script>

<style scoped>
.vector-icon {
	display: block;
	flex: none;
}
.vector-icon[data-motion="spin"] {
	animation: vector-icon-spin 1s linear infinite;
}
.vector-icon[data-motion="pulse"] {
	animation: vector-icon-pulse 2.2s ease-in-out infinite;
}
.vector-icon[data-motion="float"] {
	animation: vector-icon-float 2.6s ease-in-out infinite;
}
@keyframes vector-icon-spin {
	to {
		transform: rotate(360deg);
	}
}
@keyframes vector-icon-pulse {
	0%,
	100% {
		transform: scale(1);
		opacity: 1;
	}
	50% {
		transform: scale(1.08);
		opacity: 0.82;
	}
}
@keyframes vector-icon-float {
	0%,
	100% {
		transform: translateY(0);
	}
	50% {
		transform: translateY(-4px);
	}
}
@media (prefers-reduced-motion: reduce) {
	.vector-icon[data-motion] {
		animation: none;
	}
}
</style>
