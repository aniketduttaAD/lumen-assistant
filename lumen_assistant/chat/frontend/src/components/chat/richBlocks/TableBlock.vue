<!-- Callers: richBlocks/registry.js table entry, rendered by MessageBlockRenderer. Schema: columns[{key,label,type}] rows[]. No existing typed table block. User instruction: Implement the plan as specified. -->
<template>
	<div class="typed-table-wrap">
		<table class="typed-table">
			<thead>
				<tr>
					<th
						v-for="column in columns"
						:key="column.key"
						tabindex="0"
						:aria-label="`Sort by ${column.label || column.key}`"
						@click="handleSort(column.key)"
						@keydown="handleSortKey($event, column.key)"
					>
						{{ column.label || column.key }}
					</th>
				</tr>
			</thead>
			<tbody>
				<tr
					v-for="(row, index) in sortedRows"
					:key="index"
					:class="{ clickable: Boolean(row.doctype && row.name) }"
					:tabindex="row.doctype && row.name ? 0 : undefined"
					:aria-label="row.doctype && row.name ? `Open ${row.doctype} ${row.name}` : undefined"
					@click="handleClick(row)"
					@keydown="handleKeyDown($event, row)"
				>
					<td v-for="column in columns" :key="column.key">{{ formatValue(row[column.key], column.type) }}</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";

const props = defineProps({
	columns: { type: Array, default: () => [] },
	rows: { type: Array, default: () => [] },
});

const sortKey = ref("");
const sortDir = ref(1);

const sortedRows = computed(() => {
	const rows = [...(props.rows || [])];
	if (!sortKey.value) return rows;
	return rows.sort((a, b) => {
		const left = a?.[sortKey.value];
		const right = b?.[sortKey.value];
		if (left === right) return 0;
		return left > right ? sortDir.value : -sortDir.value;
	});
});

const siteCurrency = () =>
	(typeof window !== "undefined" && (window.frappe?.boot?.sysdefaults?.currency || window.sysdefaults?.currency)) ||
	"";

const formatValue = (value, type) => {
	if (value === null || value === undefined || value === "") return "";
	if (type === "currency") {
		const amount = Number(value);
		if (Number.isNaN(amount)) return String(value);
		const currency = siteCurrency();
		try {
			return new Intl.NumberFormat(
				undefined,
				currency ? { style: "currency", currency } : { maximumFractionDigits: 2 }
			).format(amount);
		} catch {
			return `${currency} ${amount}`.trim();
		}
	}
	if (type === "percent") return `${value}%`;
	if (type === "date") return String(value).slice(0, 10);
	return String(value);
};

const handleSort = (key) => {
	if (sortKey.value === key) sortDir.value = -sortDir.value;
	else {
		sortKey.value = key;
		sortDir.value = 1;
	}
};

const handleSortKey = (event, key) => {
	if (event.key !== "Enter" && event.key !== " ") return;
	event.preventDefault();
	handleSort(key);
};

const openForm = (row) => {
	if (!row?.doctype || !row?.name) return;
	const slug = String(row.doctype).toLowerCase().replace(/ /g, "-");
	window.location.href = `/app/${slug}/${encodeURIComponent(row.name)}`;
};

const handleClick = (row) => openForm(row);

const handleKeyDown = (event, row) => {
	if (event.key !== "Enter" && event.key !== " ") return;
	event.preventDefault();
	openForm(row);
};
</script>

<style scoped>
.typed-table-wrap {
	overflow-x: auto;
	margin: 8px 0;
}
.typed-table {
	width: 100%;
	border-collapse: collapse;
	font-size: 13px;
}
.typed-table th,
.typed-table td {
	border-bottom: 1px solid var(--ql-border, #e5e7eb);
	padding: 6px 8px;
	text-align: left;
}
.typed-table th {
	cursor: pointer;
}
.typed-table tr.clickable {
	cursor: pointer;
}
</style>
