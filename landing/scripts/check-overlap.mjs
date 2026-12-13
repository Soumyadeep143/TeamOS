/**
 * Sticky header overlap check.
 *
 * Renders the built page and, at a series of scroll offsets, screenshots only the
 * header band. If the header is opaque, those bands are pixel-identical no matter
 * what content is passing beneath it. A translucent header lets the underlying
 * text show through, so the bands differ.
 *
 * This catches a class of defect an overflow test cannot: nothing is wider than
 * the viewport, the text is just painted under a see-through bar.
 *
 * Usage (a Playwright build is needed; the repo does not vendor one):
 *   npm run build
 *   npx vite preview --port 4173 &
 *   PLAYWRIGHT=/path/to/playwright-core CHROME_PATH=/path/to/chrome \
 *     node scripts/check-overlap.mjs http://127.0.0.1:4173/
 *
 * Exits non-zero and writes the offending bands to /tmp/overlap/ when a band
 * changes, so the failure can be looked at rather than guessed about.
 */
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";

const require = createRequire(import.meta.url);
const playwrightPath = process.env.PLAYWRIGHT || "playwright-core";
const { chromium } = require(playwrightPath);

const BASE = process.argv[2] || "http://127.0.0.1:4173/";
const OUT = process.env.OUT_DIR || "/tmp/overlap";
const VIEWPORTS = [
  ["360x800", 360, 800],
  ["390x844", 390, 844],
  ["768x1024", 768, 1024],
  ["1366x768", 1366, 768],
  ["1920x1080", 1920, 1080],
];
// Offsets chosen to put different sections, headings and paragraphs under the bar.
const OFFSETS = [400, 537, 674, 811, 948, 1085, 1222, 1359, 1496, 1633, 1770, 1907];

mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});

const failures = [];
const report = [];

for (const [label, width, height] of VIEWPORTS) {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.evaluate(() => {
    document.querySelectorAll(".reveal").forEach((node) => node.setAttribute("data-shown", "true"));
  });

  const headerBox = await page.locator("header.nav").boundingBox();

  const styles = await page.evaluate(() => {
    const header = document.querySelector("header.nav");
    const cs = getComputedStyle(header);
    const alpha = /rgba?\(([^)]+)\)/.exec(cs.backgroundColor);
    return {
      background: cs.backgroundColor,
      alpha: alpha ? Number(alpha[1].split(",")[3] ?? 1) : 1,
      backdrop: cs.backdropFilter,
    };
  });

  let reference = null;
  const bands = [];
  for (const offset of OFFSETS) {
    await page.evaluate((y) => window.scrollTo(0, y), offset);
    // Long enough for the border and shadow transition to settle.
    await page.waitForTimeout(400);
    const actual = await page.evaluate(() => window.scrollY);
    // Element screenshot: the composited pixels of the header box at this scroll
    // position, so anything showing through a translucent bar lands in the capture.
    const buffer = await page.locator("header.nav").screenshot();
    const hash = createHash("sha256").update(buffer).digest("hex").slice(0, 16);
    bands.push({ offset, actual, hash, buffer });
    if (!reference) reference = hash;
  }

  const differing = bands.filter((band) => band.hash !== reference);
  if (styles.alpha < 1 || styles.backdrop !== "none") {
    failures.push({ viewport: label, reason: "header is translucent", styles });
  }
  if (differing.length) {
    failures.push({ viewport: label, reason: "header band changed with content beneath it", offsets: differing.map((band) => band.actual) });
    for (const band of differing) {
      writeFileSync(`${OUT}/${label}-${band.actual}.png`, band.buffer);
    }
  }
  writeFileSync(`${OUT}/${label}-reference.png`, bands[0].buffer);

  report.push({
    viewport: label,
    headerHeight: Math.round(headerBox.height),
    background: styles.background,
    alpha: styles.alpha,
    backdrop: styles.backdrop,
    offsets: bands.map((band) => band.actual),
    stable: differing.length === 0,
  });
  await page.close();
}

await browser.close();
console.log(JSON.stringify({ base: BASE, report, failures }, null, 1));
if (failures.length) {
  console.error(`FAIL: ${failures.length} header overlap problem(s); bands written to ${OUT}`);
  process.exit(1);
}
console.log("PASS: header band is pixel-identical at every scroll offset in every viewport");
