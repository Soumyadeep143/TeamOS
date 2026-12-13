import { describe, expect, it } from "vitest";

import { SAMPLES, SEED_CONTEXTS } from "../src/data/demo";
import { findDuplicate } from "../src/lib/similarity";

/**
 * The two sample buttons promise different outcomes: "Try a duplicate" must be
 * flagged by the duplicate check, and "Try a new note" must not be. Both are
 * checked here against the same seed feed the demo starts with, because a sample
 * that drifts into the other outcome makes the demonstration misleading.
 */
const candidates = SEED_CONTEXTS.map((item) => ({
  id: item.id,
  title: item.title,
  summary: item.summary ?? ""
}));

describe("demo samples", () => {
  it("flags the duplicate sample", () => {
    const match = findDuplicate(SAMPLES.duplicate, candidates);
    expect(match).not.toBeNull();
    expect(match!.score).toBeGreaterThanOrEqual(0.8);
  });

  it("does not flag the fresh sample", () => {
    const match = findDuplicate(SAMPLES.fresh, candidates);
    expect(match, match ? `flagged as ${match.score.toFixed(2)} similar to "${match.title}"` : "").toBeNull();
  });

  it("keeps a clear gap between the two samples", () => {
    const duplicate = findDuplicate(SAMPLES.duplicate, candidates);
    const fresh = findDuplicate(SAMPLES.fresh, candidates);
    expect(duplicate).not.toBeNull();
    expect(fresh).toBeNull();
  });
});
