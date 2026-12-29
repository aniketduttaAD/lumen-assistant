import { describe, it, expect } from "vitest";
import { fileKindLabel, isImageFile } from "./fileKind";

describe("fileKind", () => {
	it("treats image names and mime types as images", () => {
		expect(isImageFile("shot.PNG")).toBe(true);
		expect(isImageFile("notes.pdf")).toBe(false);
		expect(isImageFile("blob", "image/webp")).toBe(true);
	});

	it("labels common document types", () => {
		expect(fileKindLabel("invoice.pdf")).toBe("PDF");
		expect(fileKindLabel("photo.jpeg")).toBe("JPG");
		expect(fileKindLabel("sheet.xlsx")).toBe("XLSX");
	});
});
