import { describe, expect, it } from "vitest";
import { addItem, filterFeed, mergeInto, relativeTime, sortFeed } from "../src/lib/feed";
import { SEED_CONTEXTS } from "../src/data/demo";
import type { ContextItem } from "../src/lib/types";

const item = (over: Partial<ContextItem> = {}): ContextItem => ({
  id: "ctx-new",
  type: "page",
  title: "New share",
  summary: "Something the team should see",
  authorId: "user-1",
  createdAt: 1,
  mentions: 1,
  contributors: ["user-1"],
  ...over
});

describe("feed operations", () => {
  it("sorts newest first", () => {
    const sorted = sortFeed([item({ id: "a", createdAt: 5 }), item({ id: "b", createdAt: 90 })]);
    expect(sorted.map((entry) => entry.id)).toEqual(["b", "a"]);
  });

  it("adds without mutating the source array", () => {
    const source = [item({ id: "a", createdAt: 5 })];
    const next = addItem(source, item({ id: "b", createdAt: 50 }));
    expect(source).toHaveLength(1);
    expect(next[0].id).toBe("b");
  });

  it("merges a duplicate into one record and credits the new contributor", () => {
    const merged = mergeInto([item({ id: "a", contributors: ["user-1"], mentions: 1 })], "a", "user-2");
    expect(merged).toHaveLength(1);
    expect(merged[0].mentions).toBe(2);
    expect(merged[0].contributors).toEqual(["user-1", "user-2"]);
  });

  it("does not double count a contributor who already shared it", () => {
    const merged = mergeInto([item({ id: "a", contributors: ["user-1"], mentions: 1 })], "a", "user-1");
    expect(merged[0].contributors).toEqual(["user-1"]);
    expect(merged[0].mentions).toBe(2);
  });

  it("filters by member and by query", () => {
    const byMember = filterFeed(SEED_CONTEXTS, { memberId: "user-2", query: "" });
    expect(byMember.every((entry) => entry.contributors.includes("user-2"))).toBe(true);

    const byQuery = filterFeed(SEED_CONTEXTS, { memberId: null, query: "stripe" });
    expect(byQuery).toHaveLength(1);
    expect(byQuery[0].title).toContain("Stripe");
  });

  it("matches the URL in a search", () => {
    const hits = filterFeed(SEED_CONTEXTS, { memberId: null, query: "anthropic.com" });
    expect(hits).toHaveLength(1);
  });

  it("returns everything when the filter is empty", () => {
    expect(filterFeed(SEED_CONTEXTS, { memberId: null, query: "  " })).toHaveLength(
      SEED_CONTEXTS.length
    );
  });
});

describe("relativeTime", () => {
  const now = 1_700_000_000_000;
  it("labels fresh shares", () => {
    expect(relativeTime(now - 5_000, now)).toBe("just now");
  });
  it("labels minutes, hours and days", () => {
    expect(relativeTime(now - 7 * 60_000, now)).toBe("7m ago");
    expect(relativeTime(now - 3 * 3_600_000, now)).toBe("3h ago");
    expect(relativeTime(now - 2 * 86_400_000, now)).toBe("2d ago");
  });
});
