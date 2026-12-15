/**
 * Lumen API Client
 *
 * Aggregates per-domain API modules under `domains/` into the public
 * `api` object every Vue component imports as `import { api } from
 * "@/api/client"`. Each domain module owns one nested key
 * (`api.chat`, `api.billing`, `api.users`, …) and only imports the
 * shared transport from `_core.js`.
 *
 * Splitting this file by domain keeps each surface focused and
 * navigable — the previous single-file shape grew past 1,200 lines.
 */

import { baseCall, getCall } from "./_core";

import { approvalMode } from "./domains/approvalMode";
import { quota } from "./domains/quota";
import { capabilities } from "./domains/capabilities";
import { chat } from "./domains/chat";
import { lumenPage } from "./domains/lumenPage";
import { files } from "./domains/files";
import { init } from "./domains/init";
import { memories } from "./domains/memories";
import { models } from "./domains/models";
import { notifications } from "./domains/notifications";
import { privacy } from "./domains/privacy";
import { profile } from "./domains/profile";
import { projects } from "./domains/projects";
import { suggestions } from "./domains/suggestions";
import { home } from "./domains/home";
import { imports } from "./domains/imports";
import { feedback } from "./domains/feedback";
import { support } from "./domains/support";
import { templates } from "./domains/templates";
import { tools } from "./domains/tools";
import { user } from "./domains/user";

export const api = {
	approvalMode,
	quota,
	// Low-level escape hatches for callers that need to hit an arbitrary
	// whitelisted endpoint without going through a domain helper.
	call: baseCall,
	get: getCall,

	init,
	chat,
	user,
	capabilities,
	lumenPage,
	memories,
	profile,
	projects,
	suggestions,
	home,
	imports,
	feedback,
	support,
	templates,
	models,
	files,
	notifications,
	privacy,
	tools,
};

export default api;
