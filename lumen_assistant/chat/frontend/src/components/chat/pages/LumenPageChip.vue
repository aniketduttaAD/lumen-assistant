<template>
	<!-- Without a dock beside the chat (the Desk widget), the page opens in Desk instead. -->
	<component
		:is="dockMounted ? 'button' : 'a'"
		v-bind="dockMounted ? { type: 'button' } : { href: deskUrl }"
		class="lumen-page-chip"
		:aria-label="__('Open {0}', [chip.title])"
		@click="dockMounted && open(chip.name)"
	>
		<span class="lumen-page-chip-icon" aria-hidden="true">▤</span>
		<span class="lumen-page-chip-title">{{ chip.title }}</span>
		<span class="lumen-page-chip-version">v{{ chip.version }}</span>
		<span v-if="chip.pending" class="lumen-page-chip-pending">{{ __("Updating…") }}</span>
	</component>
</template>

<script setup>
import { computed } from "vue";

import { usePagePanel } from "@/composables/usePagePanel";
import { __ } from "@/utils/i18n";

const props = defineProps({
	// {name, title, version, pending}, from derivePageChips.
	chip: { type: Object, required: true },
});

const { open, dockMounted } = usePagePanel();
const deskUrl = computed(() => `/app/lumen-pages/${encodeURIComponent(props.chip.name)}`);
</script>

<style scoped>
.lumen-page-chip {
	display: inline-flex;
	align-items: center;
	gap: 8px;
	max-width: 100%;
	padding: 6px 12px;
	border: 1px solid var(--lumen-border);
	border-radius: 999px;
	background: var(--lumen-surface);
	color: var(--lumen-text);
	font-size: 13px;
	text-decoration: none;
	cursor: pointer;
}
.lumen-page-chip:hover {
	border-color: var(--lumen-border-hover);
	background: var(--lumen-subtle);
}
.lumen-page-chip-icon {
	color: var(--lumen-accent);
}
.lumen-page-chip-title {
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	font-weight: 500;
}
.lumen-page-chip-version,
.lumen-page-chip-pending {
	flex: none;
	color: var(--lumen-text-muted);
	font-family: var(--lumen-font-mono);
	font-size: 11px;
}
</style>
