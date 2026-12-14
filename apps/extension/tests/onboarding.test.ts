import { describe, expect, it } from "vitest";
import { ONBOARDING_KEY, ONBOARDING_STEPS, shouldShowOnboarding } from "../src/onboarding";

describe("onboarding", () => {
  it("shows on a first run", () => {
    expect(shouldShowOnboarding(null)).toBe(true);
    expect(shouldShowOnboarding({})).toBe(true);
  });

  it("stays hidden once dismissed", () => {
    expect(shouldShowOnboarding({ [ONBOARDING_KEY]: true })).toBe(false);
  });

  it("does not treat an unrelated stored value as a dismissal", () => {
    expect(shouldShowOnboarding({ [ONBOARDING_KEY]: "true" })).toBe(true);
    expect(shouldShowOnboarding({ somethingElse: true })).toBe(true);
  });

  it("describes the three things a new user has to do", () => {
    expect(ONBOARDING_STEPS).toHaveLength(3);
    for (const step of ONBOARDING_STEPS) {
      expect(step.title.length).toBeGreaterThan(0);
      expect(step.detail.length).toBeGreaterThan(20);
    }
  });
});
