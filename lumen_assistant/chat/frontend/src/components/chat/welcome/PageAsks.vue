<template>
	<section class="pa">
		<h2 class="pa-label">{{ __("On this page") }}</h2>
		<p class="pa-subject" :title="subject">{{ subject }}</p>
		<div class="pa-chips">
			<button v-for="(ask, index) in asks" :key="`${index}:${ask}`" type="button" class="pa-chip" @click="$emit('pick', ask)">
				{{ ask }}
			</button>
		</div>
	</section>
</template>

<script setup>
import { computed } from "vue";
import { __ } from "@/utils/i18n";

const props = defineProps({
	doctype: { type: String, required: true },
	// Forms only; a list page has no single document.
	name: { type: String, default: "" },
	// Already filled by fillPageAsk.
	asks: { type: Array, default: () => [] },
});
defineEmits(["pick"]);

const subject = computed(() => {
	const doctype = __(props.doctype);
	return props.name ? __("{0} {1}", [doctype, props.name]) : doctype;
});
</script>

<style scoped>
.pa {
	padding: var(--lumen-space-3);
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: var(--lumen-radius-xl);
	min-width: 0;
}
.pa-label {
	margin: 0;
	font-size: var(--lumen-label-size); font-weight: 600; text-transform: uppercase;
	letter-spacing: var(--lumen-label-tracking); color: var(--lumen-text-muted);
}
.pa-subject {
	margin: var(--lumen-space-1) 0 var(--lumen-space-2);
	font-size: 14px; font-weight: 500; color: var(--lumen-text);
	overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.pa-chips { display: flex; flex-wrap: wrap; gap: var(--lumen-space-2); }
.pa-chip {
	min-height: 36px; padding: var(--lumen-space-1) var(--lumen-space-3);
	max-width: 100%; text-align: left; cursor: pointer;
	font-family: var(--lumen-font-sans); font-size: 13px; line-height: 1.3; color: var(--lumen-accent);
	background: var(--lumen-accent-soft); border: 1px solid transparent; border-radius: 999px;
	transition: border-color 0.15s ease;
}
.pa-chip:hover { border-color: var(--lumen-accent); }
.pa-chip:focus-visible { outline: 2px solid var(--lumen-accent); outline-offset: 2px; }
</style>
