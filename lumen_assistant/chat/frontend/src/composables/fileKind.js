// Classify attached files for composer chips and sent-message cards.
// Callers: AttachedFilePreview.vue, MessageFiles.vue. Reads file names only.

const IMAGE_EXTENSIONS = new Set([
	".png",
	".jpg",
	".jpeg",
	".gif",
	".webp",
	".bmp",
	".tif",
	".tiff",
	".heic",
	".heif",
]);

export function fileExtension(name = "") {
	const dot = name.lastIndexOf(".");
	return dot === -1 ? "" : name.slice(dot).toLowerCase();
}

export function isImageFile(name = "", type = "") {
	if (type.startsWith("image/")) return true;
	return IMAGE_EXTENSIONS.has(fileExtension(name));
}

export function fileKindLabel(name = "") {
	const ext = fileExtension(name).replace(".", "").toUpperCase();
	if (!ext) return "FILE";
	if (ext === "JPEG") return "JPG";
	if (ext === "TIF") return "TIFF";
	if (ext === "HEIF") return "HEIC";
	return ext;
}
