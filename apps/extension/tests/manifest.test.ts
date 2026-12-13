import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Contract for the extension's footprint. Each assertion here failed on the build from
 * 13 December 2026: `scripting` was granted with no caller, the panel page was web
 * accessible on every site so any web page could embed it, and a content script ran in
 * every tab to inject that iframe. They are kept as tests so the footprint cannot widen
 * back without a failure.
 */
const root = join(__dirname, "..");
const manifest = JSON.parse(readFileSync(join(root, "package.json"), "utf8")).manifest as {
  permissions: string[];
  host_permissions: string[];
  web_accessible_resources?: { resources: string[]; matches: string[] }[];
};

describe("extension footprint", () => {
  it("does not request scripting, because nothing calls chrome.scripting", () => {
    expect(manifest.permissions).not.toContain("scripting");
  });

  it("does not expose the panel page to web pages", () => {
    const exposed = manifest.web_accessible_resources ?? [];
    const panel = exposed.filter((entry) => entry.resources.some((r) => r.startsWith("sidepanel")));
    expect(panel).toEqual([]);
  });

  it("does not ship a content script that runs in every tab", () => {
    expect(existsSync(join(root, "src/contents"))).toBe(false);
  });

  it("opens the panel through the side panel API, not an injected iframe", () => {
    const popup = readFileSync(join(root, "src/popup.tsx"), "utf8");
    expect(popup).toContain("sidePanel.open");
    expect(popup).not.toContain("TOGGLE_SIDEBAR");
  });

  it("does not request tabs, because <all_urls> already yields url and title", () => {
    // Measured: with tabs removed, presence still posts and the popup still opens the panel.
    expect(manifest.permissions).not.toContain("tabs");
  });

  it("keeps the permissions the product actually uses, and nothing else", () => {
    expect([...manifest.permissions].sort()).toEqual(
      ["contextMenus", "notifications", "sidePanel", "storage"].sort()
    );
  });

  it("loads the notification icon through a build-time asset import, not a runtime path", () => {
    // chrome.runtime.getURL("assets/icon.png") resolved to a file the build never emitted,
    // so the share notification could not show its icon.
    const background = readFileSync(join(root, "src/background/index.ts"), "utf8");
    expect(background).toContain('from "url:../../assets/icon.png"');
    expect(background).not.toContain('getURL("assets/icon.png")');
  });
});
