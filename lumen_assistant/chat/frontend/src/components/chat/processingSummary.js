/**
 * Client-friendly summary-text logic for ProcessingCard's status line.
 * Translates internal tool names into plain business-friendly language and
 * hides raw developer errors or stack traces from client users.
 */

import { isInternalTool } from "@/utils/internalTools";
import { describeDelegation } from "./delegationOutcome";
import { titleWord } from "@/utils/toolLabel";
import { failureReason, toolFailed } from "@/utils/toolResult";

const FRIENDLY_RUNNING = {
	get_doctype_info: "Checking page fields",
	get_doctype_logic: "Checking available buttons & options",
	search_app_knowledge: "Searching system features",
	read_app_source: "Reviewing feature details",
	list_documents: "Looking up records",
	get_document: "Reading record details",
	search_documents: "Searching records",
	create_document: "Creating record",
	update_document: "Updating record",
	document_action: "Processing document",
	generate_document: "Preparing document",
	generate_report: "Building report",
	execute_workflow: "Running workflow",
};

const FRIENDLY_DONE = {
	get_doctype_info: "Checked page fields",
	get_doctype_logic: "Checked available buttons & options",
	search_app_knowledge: "Checked system features",
	read_app_source: "Reviewed feature details",
	list_documents: "Looked up records",
	get_document: "Read record details",
	search_documents: "Searched records",
	create_document: "Created record",
	update_document: "Updated record",
	document_action: "Processed document",
	generate_document: "Prepared document",
	generate_report: "Built report",
	execute_workflow: "Completed workflow",
};

export function formatToolName(name) {
	if (!name) return "system";
	return name
		.replace(/_/g, " ")
		.replace(/([a-z])([A-Z])/g, "$1 $2")
		.split(" ")
		.map(titleWord)
		.join(" ");
}

function delegateBlocks(list) {
	return list.filter((b) => b.type === "tool_call" && b.tool_name === "delegate");
}

export function processingSummary(blocks, isStreaming, live = isStreaming) {
	const list = blocks || [];
	const lastBlock = list[list.length - 1];

	if (isStreaming && lastBlock) {
		if (lastBlock.type === "thinking" && lastBlock.isStreaming) {
			return "Thinking...";
		}
		if (lastBlock.type === "tool_call" && lastBlock.status === "running") {
			if (lastBlock.tool_name === "delegate") return "Working on subtask…";
			if (isInternalTool(lastBlock)) return "Preparing...";
			const friendly = FRIENDLY_RUNNING[lastBlock.tool_name];
			return friendly ? `${friendly}...` : "Checking your system...";
		}
	}

	const toolBlocks = list.filter((b) => b.type === "tool_call");
	const ext = toolBlocks.filter((b) => !isInternalTool(b));
	const internal = toolBlocks.filter((b) => isInternalTool(b));

	if (ext.length === 0) {
		const delegated = delegateBlocks(internal);
		if (delegated.length > 0) {
			return describeDelegation(delegated, live).text;
		}
		if (internal.length === 0) return "Ready";
		return "Prepared answer";
	}

	// A failed step must never read as done: say how many failed, and why when it is safe to show.
	const failed = ext.filter(toolFailed);
	if (failed.length) {
		const count = failed.length === 1 ? "A step failed" : `${failed.length} steps failed`;
		const reason = failureReason(failed[0], 60);
		return reason ? `${count}: ${reason}` : count;
	}

	const uniqueNames = [...new Set(ext.map((b) => b.tool_name))];
	const friendlyDone = [...new Set(uniqueNames.map((n) => FRIENDLY_DONE[n] || "Checked system data"))];

	if (friendlyDone.length === 1) {
		return friendlyDone[0];
	}
	if (friendlyDone.length === 2) {
		return `${friendlyDone[0]} & ${friendlyDone[1].charAt(0).toLowerCase() + friendlyDone[1].slice(1)}`;
	}
	return "Checked system features & records";
}

export function processingStatus(blocks, isStreaming, live = isStreaming) {
	const list = blocks || [];
	const toolBlocks = list.filter((b) => b.type === "tool_call");
	if (toolBlocks.some(toolFailed)) return "complete";
	if (!live && toolBlocks.some((b) => b.status === "running")) return "stopped";
	const delegated = delegateBlocks(toolBlocks);
	return delegated.length ? describeDelegation(delegated, live).status : "complete";
}
