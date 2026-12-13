import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Guard for the sticky header.
 *
 * The header used to be translucent (`rgba(6, 11, 24, 0.72)` over a
 * `backdrop-filter`), so body text scrolled through it as a ghost instead of
 * passing cleanly beneath. An overflow test never sees that: nothing is wider
 * than the viewport, the text is simply painted under a semi-transparent bar.
 *
 * `scripts/check-overlap.mjs` is the runtime check (it renders the page and
 * compares the header band at several scroll offsets). These assertions keep the
 * source from drifting back to a see-through header in the first place.
 */
// vitest runs with the package root as cwd; jsdom has no file:// import.meta.url.
const css = readFileSync(resolve(process.cwd(), "src/styles.css"), "utf8");

function ruleBody(selector: string): string {
  const index = css.indexOf(selector);
  expect(index, `expected a rule for ${selector}`).toBeGreaterThan(-1);
  const open = css.indexOf("{", index);
  const close = css.indexOf("}", open);
  return css.slice(open + 1, close);
}

describe("sticky header", () => {
  it("paints an opaque background", () => {
    const body = ruleBody(".nav {");
    const background = /background-color:\s*([^;]+);/.exec(body)?.[1]?.trim();
    expect(background).toBeTruthy();
    // Either a token that resolves to an opaque colour, or a literal without alpha.
    const rgba = /rgba\(([^)]+)\)/.exec(background ?? "");
    if (rgba) {
      const parts = rgba[1].split(",").map((value) => value.trim());
      expect(Number(parts[3])).toBe(1);
    } else {
      expect(background).toMatch(/var\(--ink-\d+\)|#[0-9a-f]{6}\b|rgb\(/);
    }
    // A translucent shorthand would undo the opaque base.
    const shorthand = /(^|[^-])background:\s*([^;]+);/.exec(body)?.[2];
    if (shorthand) {
      const alpha = /rgba\(([^)]+)\)/.exec(shorthand);
      if (alpha) expect(Number(alpha[1].split(",")[3])).toBe(1);
    }
  });

  it("does not rely on a blur to fake the backdrop", () => {
    expect(ruleBody(".nav {")).not.toContain("backdrop-filter");
  });

  it("keeps a border or shadow so content is visibly cut off", () => {
    const scrolled = ruleBody('.nav[data-scrolled="true"]');
    expect(scrolled).toMatch(/border-bottom-color|box-shadow/);
  });

  it("gives sections scroll margin so anchors clear the header", () => {
    expect(css).toMatch(/section\[id\]\s*\{[^}]*scroll-margin-top:\s*\d+px/);
  });
});
