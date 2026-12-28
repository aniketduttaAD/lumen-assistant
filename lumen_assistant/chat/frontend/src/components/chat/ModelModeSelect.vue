<template>
	<label v-if="options.length > 1" class="mode-select" :title="hint">
		<span class="lumen-sr-only">{{ __("Answer mode") }}</span>
		<select :value="current" data-test="mode-select" @change="pick($event.target.value)">
			<option v-for="option in options" :key="option.id" :value="option.id">{{ option.label }}</option>
		</select>
	</label>
</template>

<script setup>
import { computed } from "vue";
import { useModelStore } from "@/stores/modelStore";
import { __ } from "@/utils/i18n";

// The three plain choices. Under OpenRouter the server maps each to that tier's configured model.
const MODES = [
	{ id: "auto", label: () => __("Auto"), hint: () => __("Picks a model for each message") },
	{ id: "gemini-3.5-flash-lite", label: () => __("Fast"), hint: () => __("Quick answers at the lowest cost") },
	{ id: "gemini-4-neon", label: () => __("Deep"), hint: () => __("Harder problems; slower and costs more") },
];

const modelStore = useModelStore();

const offered = (id) =>
	id === "auto"
		? modelStore.isAutoModeEnabled
		: modelStore.models.some((m) => m.model_id === id && modelStore.isModelAccessible(m));

const options = computed(() => MODES.filter((m) => offered(m.id)).map((m) => ({ id: m.id, label: m.label() })));
const current = computed(() =>
	options.value.some((o) => o.id === modelStore.selectedModel) ? modelStore.selectedModel : "auto",
);
const hint = computed(() => MODES.find((m) => m.id === current.value)?.hint());

function pick(id) {
	modelStore.setSelectedModel(id);
}
</script>

<style scoped>
.mode-select {
	display: flex;
	justify-content: flex-end;
	margin: 0 0 4px;
}
.mode-select select {
	appearance: auto;
	background: var(--lumen-surface);
	color: var(--lumen-text-secondary);
	border: 1px solid var(--lumen-border);
	border-radius: 8px;
	padding: 2px 6px;
	font-size: 12px;
}
.mode-select select:focus-visible {
	outline: 2px solid var(--lumen-accent);
	outline-offset: 1px;
}
.lumen-sr-only {
	position: absolute;
	width: 1px;
	height: 1px;
	overflow: hidden;
	clip-path: inset(50%);
	white-space: nowrap;
}
</style>
