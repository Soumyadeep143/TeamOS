/**
 * Hero screenshot framing check.
 *
 * The hero shows the panel capture inside a device frame. Two things went wrong
 * there and both are cheap to assert:
 *
 * 1. The capture itself carried a white gutter (the panel page had no body margin
 *    reset, so the browser's default 8px showed through), which read as the tab
 *    strip being clipped at the frame edge.
 * 2. Any crop would make the frame's margins uneven, which reads as carelessness.
 *
 * So: the outer ring of the capture must be dark panel background with no light
 * pixels, and the image must sit inside the frame with equal margins on all sides
 * and its natural aspect ratio preserved.
 *
 * Usage:
 *   npm run build
 *   npx vite preview --port 4173 &
 *   PLAYWRIGHT=/path/to/playwright-core CHROME_PATH=/path/to/chrome \
 *     node scripts/check-hero-shot.mjs http://127.0.0.1:4173/
 */
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT || "playwright-core");

const BASE = process.argv[2] || "http://127.0.0.1:4173/";
const failures = [];

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});

for (const [label, width, height] of [["1366", 1366, 1120], ["1920", 1920, 1200], ["390", 390, 844]]) {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.waitForTimeout(400);

  const geometry = await page.evaluate(() => {
    const img = document.querySelector(".hero__shot img");
    if (!img) return { error: "no hero image" };
    const frame = img.closest(".shot-frame");
    const ir = img.getBoundingClientRect();
    const fr = frame.getBoundingClientRect();
    return {
      src: img.getAttribute("src"),
      gaps: {
        left: Math.round(ir.left - fr.left),
        right: Math.round(fr.right - ir.right),
        top: Math.round(ir.top - fr.top),
        bottom: Math.round(fr.bottom - ir.bottom),
      },
      renderedAspect: Number((ir.width / ir.height).toFixed(4)),
      naturalAspect: Number((img.naturalWidth / img.naturalHeight).toFixed(4)),
    };
  });

  if (geometry.error) {
    failures.push({ viewport: label, reason: geometry.error });
  } else {
    const gaps = Object.values(geometry.gaps);
    if (Math.max(...gaps) - Math.min(...gaps) > 1) {
      failures.push({ viewport: label, reason: "uneven frame margins", gaps: geometry.gaps });
    }
    if (Math.min(...gaps) < 8) {
      failures.push({ viewport: label, reason: "image sits too close to the frame edge", gaps: geometry.gaps });
    }
    if (Math.abs(geometry.renderedAspect - geometry.naturalAspect) > 0.002) {
      failures.push({ viewport: label, reason: "image aspect changed, so it is being cropped", geometry });
    }
  }

  // Pixel check on the source capture: its outer ring must be dark background.
  // Decoded through a canvas in the browser, so no image library is needed.
  if (geometry.src) {
    const file = resolve(process.cwd(), "public" + geometry.src);
    const dataUrl = "data:image/png;base64," + readFileSync(file).toString("base64");
    const decoder = await browser.newPage();
    const ring = await decoder.evaluate(async (src) => {
      const image = new Image();
      image.src = src;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      const context = canvas.getContext("2d");
      context.drawImage(image, 0, 0);
      const luminance = (x, y) => {
        const [r, g, b] = context.getImageData(x, y, 1, 1).data;
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      };
      let max = 0;
      for (let x = 0; x < image.width; x += 1) max = Math.max(max, luminance(x, 0), luminance(x, image.height - 1));
      for (let y = 0; y < image.height; y += 1) max = Math.max(max, luminance(0, y), luminance(image.width - 1, y));
      return { maxLuminance: Math.round(max), size: [image.width, image.height] };
    }, dataUrl);
    await decoder.close();
    if (ring.maxLuminance > 90) {
      failures.push({ viewport: label, reason: "capture has a light gutter or clipped ink at its edge", file, maxLuminance: ring.maxLuminance });
    }
  }

  await page.close();
}

await browser.close();
console.log(JSON.stringify({ base: BASE, failures }, null, 1));
if (failures.length) {
  console.error(`FAIL: ${failures.length} hero framing problem(s)`);
  process.exit(1);
}
console.log("PASS: hero capture has a dark edge ring and sits evenly inside its frame");
