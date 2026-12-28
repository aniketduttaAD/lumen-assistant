<template>
	<div class="mockup">
		<div class="rocket" aria-hidden="true">
			<VectorIcon name="rocket" :size="56" motion="float" />
		</div>
		<div class="streak"></div>
	</div>
</template>

<script setup>
import VectorIcon from "@/components/common/VectorIcon.vue";
</script>

<style scoped>
.mockup {
	position: relative;
	width: 160px; height: 80px;
	margin: 0 auto;
}
.rocket {
	position: absolute;
	left: 50%; top: 50%;
	transform: translate(-50%, -50%);
	color: var(--lumen-accent);
}
.streak {
	position: absolute;
	left: 0; right: 0; top: 50%;
	height: 2px;
	background: linear-gradient(90deg, transparent, var(--lumen-accent), var(--lumen-gold), transparent);
	transform: translateY(-1px);
}
</style>
