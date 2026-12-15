import { reactive } from "vue";
import { api } from "@/api/client";
import { logger } from "@/utils/logger";

export const POLL_MS = 1500;
const MAX_POLLS = 80;

// Keyed by the File object the composer holds, so a chip finds its own status.
export const attachmentStatus = reactive(new WeakMap());

/** Follow the server's reading of an uploaded file until it is ready or has failed. */
export async function followAttachment(file, fileUrl, polls = 0) {
	try {
		const result = await api.chat.attachmentStatus(fileUrl);
		if (!result?.status || result.status === "none") {
			attachmentStatus.delete(file);
			return;
		}
		attachmentStatus.set(file, { status: result.status, pages: result.pages || 0, fileUrl });
		if (result.status !== "reading" || polls >= MAX_POLLS) return;
		setTimeout(() => followAttachment(file, fileUrl, polls + 1), POLL_MS);
	} catch (err) {
		// The status is a convenience: the server reads the file again when the message is sent.
		logger.warn("Could not read the attachment status:", err);
		attachmentStatus.delete(file);
	}
}

export async function retryAttachment(file) {
	const entry = attachmentStatus.get(file);
	if (!entry) return;
	attachmentStatus.set(file, { ...entry, status: "reading" });
	await api.chat.retryAttachment(entry.fileUrl);
	await followAttachment(file, entry.fileUrl);
}
