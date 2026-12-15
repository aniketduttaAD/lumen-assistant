import { describe, it, expect } from "vitest";
import { renderMarkdown } from "./markdown.js";
import { parseRichBlocks } from "../components/chat/richBlocks/parser.js";
import DOMPurify, { isLocalResource } from "./sanitizer.js";

const dom = (html) => new DOMParser().parseFromString(html, "text/html").body;

describe("remote resources in rendered content", () => {
	it("turns a remote image into a link instead of loading it", () => {
		const body = dom(renderMarkdown("![chart](https://evil.example/p?d=secret)"));
		expect(body.querySelector("img")).toBeNull();
		const link = body.querySelector("a.md-remote-image");
		expect(link.getAttribute("href")).toBe("https://evil.example/p?d=secret");
		expect(link.textContent).toContain("evil.example");
	});

	it.each([
		'<img src="//evil.example/a.png">',
		'<img src="/files/a.png" srcset="https://evil.example/a.png 2x">',
		'<video poster="https://evil.example/a.png"></video>',
		'<video><source src="https://evil.example/a.mp4"></video>',
		'<div style="background:url(https://evil.example/a)">x</div>',
		'<svg><image href="https://evil.example/a.png"></image></svg>',
		"<style>body{background:url(https://evil.example/a)}</style>",
		'<table background="https://evil.example/a"><tr><td>x</td></tr></table>',
		'<input type="image" src="https://evil.example/a">',
	])("loads nothing from another host: %s", (markup) => {
		const html = DOMPurify.sanitize(`<p>a</p>${markup}`);
		const body = dom(html);
		for (const el of body.querySelectorAll("*")) {
			if (el.nodeName === "A") continue;
			for (const attr of el.attributes) expect(attr.value).not.toContain("evil.example");
		}
		expect(body.querySelector("style")).toBeNull();
	});

	it("keeps site files, inline data images and ordinary links", () => {
		const body = dom(
			renderMarkdown(
				"![a](/files/a.png) ![b](data:image/png;base64,AAAA) [docs](https://example.com)"
			)
		);
		expect(body.querySelectorAll("img")).toHaveLength(2);
		expect(body.querySelector("a").getAttribute("href")).toBe("https://example.com");
	});

	it("applies to rich blocks too", () => {
		const parts = parseRichBlocks("![x](https://evil.example/a.png)");
		expect(JSON.stringify(parts)).not.toContain("<img");
	});

	it("treats protocol-relative and backslash URLs as remote", () => {
		expect(isLocalResource("//evil.example/a")).toBe(false);
		expect(isLocalResource("\\\\evil.example/a")).toBe(false);
		expect(isLocalResource("/private/files/a.png")).toBe(true);
	});
});
