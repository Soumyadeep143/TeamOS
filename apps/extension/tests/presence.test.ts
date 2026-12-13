import { describe, expect, it } from "vitest";
import { isSupportedUrl, presenceActivity } from "../src/presence";

describe("presenceActivity", () => {
  it("sends the domain only", () => {
    expect(presenceActivity("https://linear.app/acme/issue/ENG-42?token=secret#comment")).toEqual({
      domain: "linear.app",
      currentActivity: "Active on linear.app"
    });
  });

  it("never includes the path, query or fragment", () => {
    const result = presenceActivity("https://bank.example.com/statement/2026-12?account=998877#top");
    expect(result?.currentActivity).toBe("Active on bank.example.com");
    expect(JSON.stringify(result)).not.toContain("998877");
    expect(JSON.stringify(result)).not.toContain("statement");
  });

  it("sends nothing that looks like a page title, because it is not given one", () => {
    const result = presenceActivity("https://mail.example.com/inbox/thread/12345");
    expect(JSON.stringify(result)).not.toContain("12345");
    expect(result?.currentActivity).not.toMatch(/Researching/);
  });

  it("sends the host only, without the port", () => {
    expect(presenceActivity("http://localhost:8000/docs")?.currentActivity).toBe("Active on localhost");
  });

  it("skips browser and extension pages", () => {
    expect(presenceActivity("chrome://settings")).toBeNull();
    expect(presenceActivity("chrome-extension://abcdefghijklmnop/sidepanel.html")).toBeNull();
    expect(presenceActivity("devtools://devtools/bundled/inspector.html")).toBeNull();
  });

  it("skips anything that is not http or https", () => {
    expect(presenceActivity("file:///home/me/secrets.txt")).toBeNull();
    expect(presenceActivity("ftp://example.com/x")).toBeNull();
    expect(presenceActivity("not a url")).toBeNull();
  });
});

describe("isSupportedUrl", () => {
  it("accepts http and https and rejects everything else", () => {
    expect(isSupportedUrl("https://example.com")).toBe(true);
    expect(isSupportedUrl("http://example.com")).toBe(true);
    expect(isSupportedUrl("about:blank")).toBe(false);
    expect(isSupportedUrl(undefined)).toBe(false);
    expect(isSupportedUrl("")).toBe(false);
  });
});
