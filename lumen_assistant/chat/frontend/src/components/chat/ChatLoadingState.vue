<template>
	<div class="loading-state">
		<LumenMark :size="48" />
		<p class="loading-text">{{ text }}</p>
	</div>
</template>

<script setup>
import LumenMark from "@/components/common/LumenMark.vue";

defineProps({
	text: { type: String, default: "Loading..." },
});
</script>

<style scoped>
.loading-state {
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
