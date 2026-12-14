import { describe, expect, it } from "vitest";
import {
  canCreateKey,
  describeLastUsed,
  isStale,
  revokeWarning,
  scopeSummary
} from "../src/apiKeys";

const now = new Date("2026-12-14T12:00:00Z");

describe("describeLastUsed", () => {
  it("says never used when it has never been used", () => {
    expect(describeLastUsed(null, now)).toBe("never used");
  });

  it("counts in hours within a day and days beyond it", () => {
    expect(describeLastUsed("2026-12-14T09:00:00Z", now)).toBe("last used 3 hours ago");
    expect(describeLastUsed("2026-12-13T11:00:00Z", now)).toBe("last used yesterday");
    expect(describeLastUsed("2026-12-11T12:00:00Z", now)).toBe("last used 3 days ago");
  });
});

describe("isStale", () => {
  it("treats a never-used key as worth revoking", () => {
    expect(isStale({ last_used_at: null }, now)).toBe(true);
  });

  it("warns at thirty days and not before", () => {
    expect(isStale({ last_used_at: "2026-11-15T12:00:00Z" }, now)).toBe(false);
    expect(isStale({ last_used_at: "2026-11-14T12:00:00Z" }, now)).toBe(true);
  });
});

describe("scopes", () => {
  it("states the consequence rather than the word", () => {
    expect(scopeSummary(["read"])).toBe("can read everything in this workspace");
    expect(scopeSummary(["read", "write"])).toContain("can change and delete everything in this workspace");
  });

  it("will not create a key without a name and a scope", () => {
    expect(canCreateKey("", ["read"])).toBe(false);
    expect(canCreateKey("CI", [])).toBe(false);
    expect(canCreateKey("CI", ["read"])).toBe(true);
  });
});

describe("revokeWarning", () => {
  it("names the key, its scopes and what stops working", () => {
    const warning = revokeWarning({ name: "Q1 dashboard", scopes: ["read", "write"] });
    expect(warning).toContain('"Q1 dashboard"');
    expect(warning).toContain("read, write");
    expect(warning).toContain("will start failing immediately");
  });
});
