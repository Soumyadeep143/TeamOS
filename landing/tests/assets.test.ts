import { describe, expect, it } from "vitest";
import { readdirSync, statSync } from "node:fs";
import { join } from "node:path";

/**
 * Guards the one rule the page cannot break: every screenshot it shows is a real
 * capture from the extension build, stored in public/shots. A missing or empty
 * file fails the suite instead of shipping a broken frame.
 */
const SHOTS = join(process.cwd(), "public", "shots");

describe("screenshot assets", () => {
  const files = readdirSync(SHOTS).filter((name) => name.endsWith(".png"));

  it("ships the captures the page references", () => {
    for (const required of [
      "01-popup.png",
      "02-dashboard.png",
      "03-team.png",
      "04-feed.png",
      "05-tasks.png",
      "07-knowledge.png",
      "09-timeline.png"
    ]) {
      expect(files).toContain(required);
    }
  });

  it("stores real image data, not placeholders", () => {
    for (const file of files) {
      const size = statSync(join(SHOTS, file)).size;
      expect(size, `${file} is suspiciously small`).toBeGreaterThan(5_000);
    }
  });
});
