<script setup>
// A tiny looping picture of what a feature does, so it reads at a glance with no text.
// Pure CSS; reduced-motion users see the finished frame.
defineProps({ feature: { type: String, required: true } });
</script>

<template>
	<div class="fpa" :class="`fpa--${feature}`" aria-hidden="true" data-test="feature-preview-art">
		<div v-if="feature === 'pages'" class="fpa-pages">
			<span style="--h: 45%"></span><span style="--h: 70%"></span><span style="--h: 55%"></span
			><span style="--h: 90%"></span>
		</div>
		<div v-else class="fpa-templates">
			<span class="slash">/</span>
			<div class="ls"><i></i><i></i><i></i></div>
		</div>
	</div>
</template>

<style scoped>
.fpa {
	position: relative;
	width: 100%;
	height: 100%;
	min-height: 56px;
	background: var(--lumen-subtle);
	overflow: hidden;
}
.fpa > div {
	position: absolute;
	inset: 18% 12%;
}

/* Pages: a chart grows. */
.fpa-pages { display: flex; align-items: flex-end; gap: 8%; border-bottom: 1px solid var(--lumen-border); }
.fpa-pages span {
	flex: 1;
	height: var(--h);
	border-radius: 3px 3px 0 0;
	background: var(--lumen-accent);
	animation: fpa-grow 3s infinite;
}
.fpa-pages span:nth-child(2) { animation-delay: 0.2s; }
.fpa-pages span:nth-child(3) { animation-delay: 0.4s; }
.fpa-pages span:nth-child(4) { animation-delay: 0.6s; }

/* Prompt templates: "/" opens a list of saved questions. */
.fpa-templates .slash {
	display: inline-block;
	padding: 0 6px;
	border-radius: 5px;
	border: 1px solid var(--lumen-border);
	background: var(--lumen-surface);
	color: var(--lumen-accent);
	font-weight: 600;
	font-size: 13px;
}
.fpa-templates .ls { margin-top: 6px; display: grid; gap: 4px; }
.fpa-templates .ls i { display: block; height: 8px; border-radius: 4px; background: var(--lumen-border); opacity: 0; animation: fpa-show 3s infinite; }
.fpa-templates .ls i:nth-child(2) { width: 80%; animation-delay: 0.3s; }
.fpa-templates .ls i:nth-child(3) { width: 60%; animation-delay: 0.6s; }

@keyframes fpa-show {
	0%, 20% { opacity: 0; }
	35%, 85% { opacity: 1; }
	100% { opacity: 0; }
}
@keyframes fpa-grow {
	0% { height: 4%; }
	35%, 85% { height: var(--h); }
	100% { height: 4%; }
}

@media (prefers-reduced-motion: reduce) {
	.fpa * { animation: none !important; opacity: 1 !important; }
}
:global(html.reduce-motion) .fpa * { animation: none !important; opacity: 1 !important; }
</style>
