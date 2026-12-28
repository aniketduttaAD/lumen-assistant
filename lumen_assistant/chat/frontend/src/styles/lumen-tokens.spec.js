import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const css = readFileSync(join(__dirname, "./lumen-tokens.css"), "utf8");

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

describe("lumen-tokens.css light tokens (spec §2.1, current theme)", () => {
  const expected = {
    "--lumen-bg": "#F5F6FB",
    "--lumen-surface": "#FFFFFF",
    "--lumen-subtle": "#EEF0F8",
    "--lumen-border": "#E2E5F0",
    "--lumen-border-hover": "#C9CEE0",
    "--lumen-text": "#12141C",
    "--lumen-text-secondary": "#4B5163",
    "--lumen-text-muted": "#6B7289",
    "--lumen-accent": "#4F46E5",
    "--lumen-accent-hover": "#4338CA",
    "--lumen-accent-soft": "rgba(79, 70, 229, 0.10)",
    "--lumen-gold": "#0891B2",
    "--lumen-gold-soft": "rgba(8, 145, 178, 0.12)",
    "--lumen-success": "#0F766E",
    "--lumen-warning": "#B45309",
    "--lumen-danger": "#DC2626",
  };
  for (const [name, value] of Object.entries(expected)) {
    it(`${name} === ${value}`, () => {
      expect(firstValue(name)).toBe(value);
    });
  }
});

describe("lumen-tokens.css dark tokens (spec §2.1 dark)", () => {
  const expected = {
    "--lumen-bg": "#0B1020",
    "--lumen-surface": "#12182B",
    "--lumen-subtle": "#1B2340",
    "--lumen-border": "#2C3658",
    "--lumen-text": "#F4F6FF",
    "--lumen-text-secondary": "#C5CBE0",
    "--lumen-accent": "#818CF8",
    "--lumen-gold": "#22D3EE",
  };
  for (const [name, value] of Object.entries(expected)) {
    it(`dark ${name} === ${value}`, () => {
      expect(darkValue(name)).toBe(value);
    });
  }
});

describe("lumen-tokens.css spacing & radius scale (spec §2.3)", () => {
  it("spacing scale is 4/8/12/16/24/32/48", () => {
    expect(firstValue("--lumen-space-1")).toBe("4px");
    expect(firstValue("--lumen-space-2")).toBe("8px");
    expect(firstValue("--lumen-space-3")).toBe("12px");
    expect(firstValue("--lumen-space-4")).toBe("16px");
    expect(firstValue("--lumen-space-6")).toBe("24px");
    expect(firstValue("--lumen-space-8")).toBe("32px");
    expect(firstValue("--lumen-space-12")).toBe("48px");
  });
  it("radius scale is 6/8/10/12/14", () => {
    expect(firstValue("--lumen-radius-sm")).toBe("6px");
    expect(firstValue("--lumen-radius-md")).toBe("8px");
    expect(firstValue("--lumen-radius-lg")).toBe("10px");
    expect(firstValue("--lumen-radius-xl")).toBe("12px");
    expect(firstValue("--lumen-radius-2xl")).toBe("14px");
  });
});

describe("data-viz palette is indigo-anchored", () => {
  it("viz-1 is the brand indigo", () => {
    expect(firstValue("--lumen-viz-1")).toBe("#4F46E5");
  });
  it("defines at least 8 viz colors", () => {
    for (let i = 1; i <= 8; i++) {
      expect(firstValue(`--lumen-viz-${i}`)).toBeTruthy();
    }
  });
});
