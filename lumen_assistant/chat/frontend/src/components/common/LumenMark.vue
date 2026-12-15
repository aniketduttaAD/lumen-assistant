<template>
	<img class="lumen-mark" :src="LOGO" :width="size" :height="size" alt="" />
</template>

<script setup>
const LOGO = "/assets/lumen_assistant/images/LUMEN_mark.svg";

defineProps({
	size: { type: Number, default: 40 },
});
</script>

<style scoped>
.lumen-mark {
	border-radius: 22%;
	flex: none;
}
</style>
