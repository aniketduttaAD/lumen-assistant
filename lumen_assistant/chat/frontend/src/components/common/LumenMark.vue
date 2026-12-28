<template>
	<img class="lumen-mark" :src="src" :width="size" :height="size" alt="" />
</template>

<script setup>
import { computed } from "vue";
import { lumenMarkSrc } from "@/utils/lumenBrand";

const props = defineProps({
	size: { type: Number, default: 40 },
});

const src = computed(() => lumenMarkSrc(props.size));
</script>

<style scoped>
.lumen-mark {
	object-fit: contain;
	flex: none;
}
</style>
