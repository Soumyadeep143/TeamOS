import { describe, expect, it } from "vitest";

import { presenceActivity, isSupportedUrl, TITLE_PREVIEW_LENGTH } from "../src/presence";

/**
 * Presence is the only browser content that leaves the extension, so what it may say
 * is worth pinning. The product's promise is where you are working, not what you are
 * reading: the domain plus a short title preview, and never the path, the query string
 * or any page content.
 */
describe("presence", () => {
  it("sends the domain and a truncated title", () => {
    const activity = presenceActivity(
      "https://example.com/pricing/enterprise?plan=gold#faq",
      "Enterprise pricing and the contract terms you asked about"
    );
    expect(activity).not.toBeNull();
    expect(activity!.domain).toBe("example.com");
    expect(activity!.currentActivity).toBe(
      `Active on example.com (Researching: ${"Enterprise pricing and the contr".slice(0, TITLE_PREVIEW_LENGTH)})`
    );
  });

  it("never includes the path, query string or fragment", () => {
    const activity = presenceActivity("https://example.com/secret/project?token=abc#part", "A page");
    expect(activity!.currentActivity).not.toContain("/secret");
    expect(activity!.currentActivity).not.toContain("token=abc");
    expect(activity!.currentActivity).not.toContain("#part");
  });

  it("truncates a long title to the preview length", () => {
    const long = "x".repeat(200);
    const activity = presenceActivity("https://example.com/", long);
    const preview = activity!.currentActivity.split("Researching: ")[1].replace(")", "");
    expect(preview).toHaveLength(TITLE_PREVIEW_LENGTH);
  });

  it("says only the domain when there is no title", () => {
    expect(presenceActivity("https://example.com/a", "")!.currentActivity).toBe("Active on example.com");
    expect(presenceActivity("https://example.com/a", undefined)!.currentActivity).toBe("Active on example.com");
  });

  it("ignores browser and extension pages", () => {
    for (const url of [
      "chrome://settings",
      "chrome-extension://abc/sidepanel.html",
      "about:blank",
      "devtools://devtools/bundled/inspector.html",
      "view-source:https://example.com",
      "edge://settings"
    ]) {
      expect(presenceActivity(url, "Some title")).toBeNull();
      expect(isSupportedUrl(url)).toBe(false);
    }
  });

  it("ignores anything that is not http or https", () => {
    expect(isSupportedUrl("file:///etc/passwd")).toBe(false);
    expect(isSupportedUrl("data:text/html,<h1>hi</h1>")).toBe(false);
    expect(isSupportedUrl("javascript:alert(1)")).toBe(false);
    expect(isSupportedUrl("")).toBe(false);
    expect(isSupportedUrl(null)).toBe(false);
  });

  it("accepts ordinary web pages", () => {
    expect(isSupportedUrl("https://example.com")).toBe(true);
    expect(isSupportedUrl("http://localhost:5173/app")).toBe(true);
  });
});
