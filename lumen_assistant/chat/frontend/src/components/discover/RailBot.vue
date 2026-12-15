<script setup>
import { computed } from "vue";
import { __ } from "@/utils/i18n";

/** The Lumen mark at the top of the rail: the link home. */
const appLogo = computed(() => (typeof window !== "undefined" && window.app_logo) || "/assets/lumen_assistant/images/LUMEN_mark.svg");
</script>

<template>
	<router-link to="/chat" class="rail-bot" :aria-label="__('Home')" :title="__('Home')">
		<img :src="appLogo" alt="" class="rail-brand-logo" />
	</router-link>
</template>

<style scoped>
.rail-bot {
	position: relative; display: flex; align-items: center; justify-content: center;
	width: 2.5rem; height: 2.5rem; padding: 4px; border: 1px solid var(--ql-border);
	border-radius: 10px; background: var(--ql-surface); cursor: pointer;
	box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
}
.rail-brand-logo {
	width: 1.75rem; height: 1.75rem; object-fit: contain; border-radius: 6px;
}
.rail-bot:focus-visible { outline: 2px solid var(--ql-accent); outline-offset: 2px; }
.bot-ring circle { fill: none; stroke-width: 3; }
.ring-seg { stroke: var(--ql-subtle); transition: stroke 0.4s ease; }
.ring-seg.done { stroke: var(--power-color); }
.unlocked { animation: bot-pop 0.6s ease 2; }
@keyframes bot-pop { 50% { transform: scale(1.12); } }
@media (prefers-reduced-motion: reduce) {
	.unlocked { animation: none; }
	.ring-seg { transition: none; }
}
</style>
