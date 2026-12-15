import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const css = readFileSync(join(__dirname, "./quiet-ledger.css"), "utf8");

// Pull the value of `name` from the FIRST block that defines it (the :root light block).
function firstValue(name) {
  const m = css.match(new RegExp(`${name}\\s*:\\s*([^;]+);`));
  return m ? m[1].trim() : null;
}

// Pull the value of `name` from inside the [data-theme="dark"] { ... } block.
function darkValue(name) {
  const block = css.match(/\[data-theme="dark"\]\s*\{([\s\S]*?)\}/);
  if (!block) return null;
  const m = block[1].match(new RegExp(`${name}\\s*:\\s*([^;]+);`));
  return m ? m[1].trim() : null;
}

describe("quiet-ledger.css light tokens (spec §2.1, current theme)", () => {
  const expected = {
    "--ql-bg": "#F5F6F7",
    "--ql-surface": "#FFFFFF",
    "--ql-subtle": "#EEF0F2",
    "--ql-border": "#E4E6E9",
    "--ql-border-hover": "#D0D4D8",
    "--ql-text": "#1A1D21",
    "--ql-text-secondary": "#4B5563",
    "--ql-text-muted": "#6B7280",
    "--ql-accent": "#1D5C4E",
    "--ql-accent-hover": "#164A3F",
    "--ql-accent-soft": "rgba(29, 92, 78, 0.10)",
    "--ql-gold": "#D97706",
    "--ql-gold-soft": "rgba(217, 119, 6, 0.12)",
    "--ql-success": "#059669",
    "--ql-warning": "#D97706",
    "--ql-danger": "#DC2626",
  };
  for (const [name, value] of Object.entries(expected)) {
    it(`${name} === ${value}`, () => {
      expect(firstValue(name)).toBe(value);
    });
  }
});

describe("quiet-ledger.css dark tokens (spec §2.1 Ink Ledger)", () => {
  const expected = {
    "--ql-bg": "#0B1120",
    "--ql-surface": "#111827",
    "--ql-subtle": "#1E293B",
    "--ql-border": "#334155",
    "--ql-text": "#F8FAFC",
    "--ql-text-secondary": "#CBD5E1",
    "--ql-accent": "#14B8A6",
    "--ql-gold": "#F59E0B",
  };
  for (const [name, value] of Object.entries(expected)) {
    it(`dark ${name} === ${value}`, () => {
      expect(darkValue(name)).toBe(value);
    });
  }
});

describe("quiet-ledger.css spacing & radius scale (spec §2.3)", () => {
  it("spacing scale is 4/8/12/16/24/32/48", () => {
    expect(firstValue("--ql-space-1")).toBe("4px");
    expect(firstValue("--ql-space-2")).toBe("8px");
    expect(firstValue("--ql-space-3")).toBe("12px");
    expect(firstValue("--ql-space-4")).toBe("16px");
    expect(firstValue("--ql-space-6")).toBe("24px");
    expect(firstValue("--ql-space-8")).toBe("32px");
    expect(firstValue("--ql-space-12")).toBe("48px");
  });
  it("radius scale is 6/8/10/12/14", () => {
    expect(firstValue("--ql-radius-sm")).toBe("6px");
    expect(firstValue("--ql-radius-md")).toBe("8px");
    expect(firstValue("--ql-radius-lg")).toBe("10px");
    expect(firstValue("--ql-radius-xl")).toBe("12px");
    expect(firstValue("--ql-radius-2xl")).toBe("14px");
  });
});

describe("data-viz palette is teal-anchored (spec §2.4)", () => {
  it("viz-1 is the brand teal", () => {
    expect(firstValue("--ql-viz-1")).toBe("#0F6E5C");
  });
  it("defines at least 8 viz colors", () => {
    for (let i = 1; i <= 8; i++) {
      expect(firstValue(`--ql-viz-${i}`)).toBeTruthy();
    }
  });
});
