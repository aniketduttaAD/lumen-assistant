<!-- Callers: richBlocks/registry.js status-list entry, rendered by MessageBlockRenderer. Schema: items[{label,status,color,doctype,name}]. No existing status-list block. User instruction: Implement the plan as specified. -->
<template>
	<ul class="status-list" role="list">
		<li
			v-for="(item, index) in items"
			:key="index"
			class="status-row"
			:class="{ clickable: Boolean(item.doctype && item.name) }"
			:tabindex="item.doctype && item.name ? 0 : undefined"
			:aria-label="item.doctype && item.name ? `Open ${item.doctype} ${item.name}` : item.label"
			@click="handleClick(item)"
			@keydown="handleKeyDown($event, item)"
		>
			<span class="status-label">{{ item.label }}</span>
			<span class="status-pill" :style="{ backgroundColor: item.color || '#64748b' }">{{ item.status }}</span>
		</li>
	</ul>
</template>

<script setup>
defineProps({
	items: { type: Array, default: () => [] },
});

const openForm = (item) => {
	if (!item?.doctype || !item?.name) return;
	const slug = String(item.doctype).toLowerCase().replace(/ /g, "-");
	window.location.href = `/app/${slug}/${encodeURIComponent(item.name)}`;
};

const handleClick = (item) => openForm(item);

const handleKeyDown = (event, item) => {
	if (event.key !== "Enter" && event.key !== " ") return;
	event.preventDefault();
	openForm(item);
};
</script>

<style scoped>
.status-list {
	list-style: none;
	margin: 8px 0;
	padding: 0;
	display: flex;
	flex-direction: column;
	gap: 6px;
}
.status-row {
	display: flex;
	justify-content: space-between;
	align-items: center;
	gap: 12px;
	padding: 8px 10px;
	border: 1px solid var(--ql-border, #e5e7eb);
	border-radius: 8px;
}
.status-row.clickable {
	cursor: pointer;
}
.status-pill {
	color: #fff;
	border-radius: 999px;
	padding: 2px 8px;
	font-size: 12px;
}
</style>
