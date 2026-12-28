<template>
	<div class="confirmation">
		<div class="check"><VectorIcon name="check" :size="32" motion="pulse" /></div>
		<h3>{{ title }}</h3>
		<p class="thanks">Thanks — your feedback was saved on this site.</p>
		<div class="actions">
			<button type="button" class="btn-primary" @click="$emit('done')">Done</button>
		</div>
	</div>
</template>

<script setup>
import VectorIcon from "@/components/common/VectorIcon.vue";

defineProps({
	title: { type: String, default: "Thanks!" },
	ticketId: { type: String, default: null },
});
defineEmits(["done"]);
</script>

<style scoped>
.confirmation { text-align: center; padding: 1rem 0; color: var(--lumen-text); }
.confirmation h3 { color: var(--lumen-text); }
.check { display: flex; justify-content: center; color: var(--lumen-success); }
.track-link { display: inline-block; margin: 0.5rem 0; color: var(--lumen-accent); background: none; border: none; cursor: pointer; font: inherit; padding: 0; }
.thanks { color: var(--lumen-text-muted); }
.actions { margin-top: 1rem; }
.btn-primary { padding: 0.5rem 1.25rem; border-radius: var(--lumen-radius-sm); border: none; background: var(--lumen-accent); color: #fff; cursor: pointer; }
</style>
