<template>
	<section class="qhd" aria-label="Questions you can ask">
		<h2 class="qhd-heading">{{ __("Questions you can ask") }}</h2>
		<div class="qhd-grid">
			<article v-for="card in CARDS" :key="card.id" class="qhd-card">
				<h3 class="qhd-cat">{{ card.title }}</h3>
				<ul class="qhd-list">
					<li v-for="(q, idx) in card.questions" :key="idx">
						<button type="button" class="qhd-link" @click="$emit('ask', q)">
							<span class="qhd-q">{{ q }}</span>
							<span class="qhd-arrow" aria-hidden="true">→</span>
						</button>
					</li>
				</ul>
			</article>
		</div>
	</section>
</template>

<script setup>
import { __ } from "@/utils/i18n";

defineProps({
	compact: { type: Boolean, default: false },
});
defineEmits(["ask"]);

const CARDS = [
	{
		id: "sales",
		title: __("Sales & Billing"),
		questions: [
			__("How do I create a Credit Note from a Sales Invoice?"),
			__("Show overdue Sales Invoices"),
			__("Which Sales Orders are not billed yet?"),
		],
	},
	{
		id: "stock",
		title: __("Inventory"),
		questions: [
			__("How do I add stock from a Sales Invoice?"),
			__("Which items are low in stock?"),
			__("Show stock balance by warehouse"),
		],
	},
	{
		id: "reports",
		title: __("Reports"),
		questions: [
			__("Get the customer-wise invoice report"),
			__("Which customers owe us the most?"),
			__("Show this month's sales by item"),
		],
	},
	{
		id: "maps",
		title: __("Addresses & Maps"),
		questions: [
			__("How do I bulk sync geolocation in addresses?"),
			__("Which addresses have no latitude or longitude?"),
			__("How do I add a new customer address?"),
		],
	},
];
</script>

<style scoped>
.qhd {
	width: 100%;
	margin-top: 8px;
}
.qhd-heading {
	margin: 0 0 14px;
	font-size: 15px;
	font-weight: 650;
	color: var(--lumen-text);
}
.qhd-grid {
	display: grid;
	grid-template-columns: repeat(2, minmax(0, 1fr));
	gap: 14px;
}
.qhd-card {
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 14px;
	padding: 16px 16px 10px;
	box-shadow: 0 1px 2px rgba(26, 29, 33, 0.03);
	transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
}
.qhd-card:hover {
	border-color: var(--lumen-border-hover);
	box-shadow: 0 4px 14px rgba(26, 29, 33, 0.06);
	transform: translateY(-1px);
}
.qhd-cat {
	margin: 0 0 10px;
	font-size: 13px;
	font-weight: 650;
	color: var(--lumen-accent);
}
.qhd-list {
	list-style: none;
	margin: 0;
	padding: 0;
}
.qhd-list li + li {
	border-top: 1px solid var(--lumen-border);
}
.qhd-link {
	width: 100%;
	display: flex;
	align-items: flex-start;
	justify-content: space-between;
	gap: 10px;
	padding: 10px 0;
	background: transparent;
	border: none;
	text-align: left;
	cursor: pointer;
	color: var(--lumen-text);
}
.qhd-link:hover .qhd-q {
	color: var(--lumen-accent);
}
.qhd-q {
	flex: 1;
	font-size: 13.5px;
	font-weight: 450;
	line-height: 1.4;
	transition: color 0.15s ease;
}
.qhd-arrow {
	flex: none;
	margin-top: 1px;
	font-size: 14px;
	color: var(--lumen-text-muted);
	opacity: 0.7;
}
.qhd-link:hover .qhd-arrow {
	color: var(--lumen-accent);
	opacity: 1;
}
@media (max-width: 719px) {
	.qhd-grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
	.qhd-card { transition: none; }
	.qhd-card:hover { transform: none; }
}
</style>
