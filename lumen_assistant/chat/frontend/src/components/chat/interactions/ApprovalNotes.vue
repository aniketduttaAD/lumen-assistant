<template>
	<div v-if="placement" class="approval-note" :class="{ 'note-warning': placement.warning }" data-test="placement">
		{{ placement.sentence }}
	</div>
	<div v-if="rename" class="approval-note note-warning" data-test="rename-notice">{{ rename }}</div>
	<div v-if="notice" class="approval-note" data-test="condition-notice">{{ notice }}</div>
	<div v-if="syntaxErrors.length" class="approval-note note-warning" data-test="js-syntax">
		{{ __("This JavaScript does not parse, so it cannot be approved:") }}
		<div v-for="e in syntaxErrors" :key="e">{{ e }}</div>
	</div>
	<div v-if="codeWarnings.length" class="approval-note note-warning" data-test="code-warnings">
		{{ __("Names this site does not know:") }}
		<div v-for="w in codeWarnings" :key="w">{{ w }}</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { __ } from "@/utils/i18n";
import { conditionNotice, renameNotice } from "./customisation";
import { jsSyntaxErrors } from "./jsSyntax";
import { useFieldPlacement } from "./useFieldPlacement";

const props = defineProps({
	block: { type: Object, required: true },
});

const placement = useFieldPlacement(() => props.block);
const rename = computed(() => renameNotice(props.block.tool_name, props.block.input));
const notice = computed(() => conditionNotice(props.block.tool_name, props.block.input));
const syntaxErrors = computed(() => jsSyntaxErrors(props.block.tool_name, props.block.input));
// Server-side checks against the installed code (utils/code_checks.py), on the interrupt reason.
const codeWarnings = computed(() => props.block.interrupts?.[0]?.reason?.code_warnings || []);
</script>

<style scoped>
.approval-note {
	grid-column: 1 / -1;
	margin: 0;
	font-size: 12.5px;
	line-height: 1.5;
	color: var(--lumen-text-secondary);
}

.note-warning {
	padding: 6px 8px;
	border-radius: 6px;
	background: var(--lumen-gold-soft);
	color: var(--lumen-warning);
}
</style>
