<template>
	<div v-if="files.length > 0" class="file-tray">
		<div class="file-tray-head">
			<span>{{ files.length }} {{ files.length === 1 ? "file" : "files" }} ready to send</span>
			<span class="file-tray-hint">Up to 5 files, 50 MB together</span>
		</div>
		<div class="file-preview-row">
			<article
				v-for="(file, index) in files"
				:key="fileKey(file, index)"
				class="file-card"
				:class="{
					'file-card-image': isImage(file),
					'file-card-failed': attachmentStatus.get(file)?.status === 'failed',
					'file-card-reading': attachmentStatus.get(file)?.status === 'reading',
				}"
			>
				<button
					v-if="isImage(file) && previewUrls.get(file)"
					type="button"
					class="file-thumb"
					:aria-label="`Preview ${file.name}`"
					@click="openPreview(file)"
				>
					<img :src="previewUrls.get(file)" :alt="file.name" />
				</button>
				<div v-else class="file-kind" aria-hidden="true">{{ fileKindLabel(file.name) }}</div>

				<div class="file-copy">
					<span class="file-name" :title="file.name">{{ file.name }}</span>
					<span class="file-meta">
						<span class="file-size">{{ formatFileSize(file.size) }}</span>
						<span
							v-if="attachmentStatus.get(file)"
							class="file-status"
							role="status"
							data-test="file-status"
						>
							{{ statusText(attachmentStatus.get(file)) }}
						</span>
					</span>
					<button
						v-if="attachmentStatus.get(file)?.status === 'failed'"
						type="button"
						class="file-retry"
						@click="retryAttachment(file)"
					>
						{{ __("Retry") }}
					</button>
				</div>

				<button
					type="button"
					class="file-remove"
					:aria-label="`Remove ${file.name}`"
					@click="$emit('remove', index)"
				>
					<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
						<path
							stroke-linecap="round"
							stroke-linejoin="round"
							stroke-width="2"
							d="M6 18L18 6M6 6l12 12"
						/>
					</svg>
				</button>
			</article>
		</div>
		<FilePreviewLightbox
			:open="!!previewFile"
			:src="previewFile ? previewUrls.get(previewFile) || '' : ''"
			:title="previewFile?.name || ''"
			@close="previewFile = null"
		/>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from "vue";
import { formatFileSize } from "@/composables/useFormatters";
import { attachmentStatus, retryAttachment } from "@/composables/attachmentStatus";
import { fileKindLabel, isImageFile } from "@/composables/fileKind";
import FilePreviewLightbox from "@/components/chat/FilePreviewLightbox.vue";
import { __ } from "@/utils/i18n";

const props = defineProps({
	files: { type: Array, default: () => [] },
});
defineEmits(["remove"]);

const previewUrls = ref(new Map());
const previewFile = ref(null);

function isImage(file) {
	return isImageFile(file?.name || "", file?.type || "");
}

function fileKey(file, index) {
	return `${file.name}-${file.size}-${file.lastModified || index}`;
}

function statusText({ status, pages }) {
	if (status === "reading") return __("Reading…");
	if (status === "failed") return __("Couldn't read");
	return pages > 1 ? __("Ready, {0} pages", [pages]) : __("Ready");
}

function revokeMissing(nextFiles) {
	const keep = new Set(nextFiles);
	for (const [file, url] of previewUrls.value.entries()) {
		if (keep.has(file)) continue;
		URL.revokeObjectURL(url);
		previewUrls.value.delete(file);
	}
}

function syncPreviews(files) {
	revokeMissing(files);
	for (const file of files) {
		if (!isImage(file) || previewUrls.value.has(file)) continue;
		previewUrls.value.set(file, URL.createObjectURL(file));
	}
	previewUrls.value = new Map(previewUrls.value);
	if (previewFile.value && !files.includes(previewFile.value)) previewFile.value = null;
}

function openPreview(file) {
	previewFile.value = file;
}

watch(
	() => props.files.slice(),
	(files) => syncPreviews(files),
	{ immediate: true }
);

onBeforeUnmount(() => {
	for (const url of previewUrls.value.values()) URL.revokeObjectURL(url);
	previewUrls.value.clear();
});
</script>

<style scoped>
.file-tray {
	margin-bottom: 0.7rem;
}

.file-tray-head {
	display: flex;
	align-items: baseline;
	justify-content: space-between;
	gap: 0.75rem;
	margin-bottom: 0.45rem;
	font-size: 0.75rem;
	font-weight: 600;
	color: var(--lumen-text-secondary);
}

.file-tray-hint {
	font-weight: 500;
	color: var(--lumen-text-muted);
}

.file-preview-row {
	display: flex;
	flex-wrap: wrap;
	gap: 0.55rem;
}

.file-card {
	display: grid;
	grid-template-columns: auto minmax(0, 1fr) auto;
	align-items: center;
	gap: 0.6rem;
	min-width: min(100%, 220px);
	max-width: 280px;
	padding: 0.45rem 0.5rem 0.45rem 0.45rem;
	background: var(--lumen-surface);
	border: 1px solid var(--lumen-border);
	border-radius: 0.85rem;
	box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.file-card-reading {
	border-color: color-mix(in srgb, var(--lumen-accent) 35%, var(--lumen-border));
}

.file-card-failed {
	border-color: color-mix(in srgb, var(--lumen-danger) 45%, var(--lumen-border));
}

.file-thumb,
.file-kind {
	width: 2.6rem;
	height: 2.6rem;
	border-radius: 0.6rem;
	overflow: hidden;
	flex-shrink: 0;
}

.file-thumb {
	padding: 0;
	border: none;
	background: var(--lumen-subtle);
	cursor: pointer;
}

.file-thumb img {
	display: block;
	width: 100%;
	height: 100%;
	object-fit: cover;
}

.file-kind {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	background: var(--lumen-accent-soft);
	color: var(--lumen-accent);
	font-size: 0.62rem;
	font-weight: 700;
	letter-spacing: 0.03em;
}

.file-copy {
	min-width: 0;
	display: flex;
	flex-direction: column;
	gap: 0.1rem;
}

.file-name {
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
	font-size: 0.8rem;
	font-weight: 600;
	color: var(--lumen-text);
}

.file-meta {
	display: flex;
	flex-wrap: wrap;
	gap: 0.35rem;
	font-size: 0.7rem;
	color: var(--lumen-text-muted);
}

.file-retry {
	align-self: flex-start;
	padding: 0;
	border: none;
	background: none;
	font-size: 0.72rem;
	font-weight: 600;
	color: var(--lumen-accent);
	cursor: pointer;
}

.file-remove {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 1.6rem;
	height: 1.6rem;
	border: none;
	border-radius: 0.45rem;
	background: transparent;
	color: var(--lumen-text-muted);
	cursor: pointer;
}

.file-remove:hover {
	color: var(--lumen-danger);
	background: color-mix(in srgb, var(--lumen-danger) 12%, transparent);
}

.file-remove svg {
	width: 0.9rem;
	height: 0.9rem;
}

@media (max-width: 640px) {
	.file-tray-head {
		flex-direction: column;
		align-items: flex-start;
		gap: 0.15rem;
	}

	.file-card {
		max-width: 100%;
		width: 100%;
	}
}
</style>
