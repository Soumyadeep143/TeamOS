import { describe, expect, it } from "vitest";
import { duplicateExplanation, notificationTitle } from "../src/duplicates";
import type { Notification } from "@teamos/types";

function duplicate(data: Record<string, unknown>): Notification {
  return {
    notification_id: "notif-1",
    type: "duplicate_found",
    message: "Similar page found, 87.0% similarity, uploaded by user-2",
    data,
    read: false,
    created_at: new Date().toISOString()
  };
}

describe("duplicateExplanation", () => {
  it("names the matched item, the author and the score", () => {
    const result = duplicateExplanation(
      duplicate({ similarity_score: 0.87, matched_title: "Pricing page", created_by: "user-2" })
    );
    expect(result?.percent).toBe(87);
    expect(result?.summary).toBe('This looks 87% similar to "Pricing page", shared by user-2.');
  });

  it("reads a score given as a percentage as well as a fraction", () => {
    expect(duplicateExplanation(duplicate({ similarity_score: 91, matched_title: "A" }))?.percent).toBe(91);
    expect(duplicateExplanation(duplicate({ similarity_score: 0.91, matched_title: "A" }))?.percent).toBe(91);
  });

  it("always states the threshold and that it is not a verdict", () => {
    const result = duplicateExplanation(duplicate({ similarity_score: 0.8, matched_title: "A" }));
    expect(result?.caveat).toContain("80% threshold");
    expect(result?.caveat).toContain("not a verdict");
  });

  it("does not invent a score it was not given", () => {
    const result = duplicateExplanation(duplicate({ matched_title: "Pricing page" }));
    expect(result?.summary).toBe('This looks similar to "Pricing page", shared by a teammate.');
  });

  it("is null for anything that is not a duplicate notification", () => {
    const other = { ...duplicate({}), type: "task_assigned" };
    expect(duplicateExplanation(other)).toBeNull();
  });
});

describe("notificationTitle", () => {
  it("gives a readable title and falls back to the raw type", () => {
    expect(notificationTitle(duplicate({}))).toBe("Possible duplicate");
    expect(notificationTitle({ ...duplicate({}), type: "user_joined" })).toBe("User joined");
  });
});
