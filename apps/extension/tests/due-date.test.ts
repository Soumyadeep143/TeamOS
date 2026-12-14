import { describe, expect, it, vi, afterEach, beforeEach } from "vitest";
import { formatDueDate } from "../src/sidepanel/Tasks";

/**
 * The label a person reads, not the date string. "Due today" is what someone scans for,
 * and a past date has to say so rather than looking like a future one.
 */
function isoDaysFromToday(offset: number): string {
  const now = new Date();
  const target = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
  const month = String(target.getMonth() + 1).padStart(2, "0");
  const day = String(target.getDate()).padStart(2, "0");
  return `${target.getFullYear()}-${month}-${day}`;
}

describe("formatDueDate", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 11, 14, 9, 0, 0)); // 14 December 2026, local
  });
  afterEach(() => vi.useRealTimers());

  it("says today for today", () => {
    expect(formatDueDate("2026-12-14")).toBe("Due today");
  });

  it("says tomorrow for tomorrow", () => {
    expect(formatDueDate("2026-12-15")).toBe("Due tomorrow");
  });

  it("says yesterday for yesterday", () => {
    expect(formatDueDate("2026-12-13")).toBe("Due yesterday");
  });

  it("shows a future date as a date", () => {
    expect(formatDueDate("2026-12-20")).toMatch(/^Due Dec/);
  });

  it("marks a past date as past rather than as a plain date", () => {
    expect(formatDueDate("2026-12-01")).toMatch(/^Was due Dec/);
  });

  it("does not drift across a month boundary", () => {
    expect(formatDueDate(isoDaysFromToday(1))).toBe("Due tomorrow");
    expect(formatDueDate(isoDaysFromToday(-1))).toBe("Due yesterday");
  });
});
