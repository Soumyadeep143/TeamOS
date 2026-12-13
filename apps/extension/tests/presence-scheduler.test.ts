import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createPresenceScheduler } from "../src/presence-scheduler";

describe("createPresenceScheduler", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("flushes the newest tab, not the one that happened to arrive first", () => {
    const seen: string[] = [];
    const scheduler = createPresenceScheduler((a) => seen.push(a.url), 3000);

    // The old boolean guard flushed "about:blank" here and dropped the real page.
    scheduler.schedule("about:blank", "about:blank");
    scheduler.schedule("https://example.com/", "Example Domain");
    scheduler.schedule("https://www.iana.org/help/example-domains", "Example Domains");

    vi.advanceTimersByTime(2999);
    expect(seen).toEqual([]);

    vi.advanceTimersByTime(1);
    expect(seen).toEqual(["https://www.iana.org/help/example-domains"]);
  });

  it("flushes again for a change that arrives after the first flush", () => {
    const seen: string[] = [];
    const scheduler = createPresenceScheduler((a) => seen.push(a.url), 3000);

    scheduler.schedule("https://one.example/", "One");
    vi.advanceTimersByTime(3000);
    scheduler.schedule("https://two.example/", "Two");
    vi.advanceTimersByTime(3000);

    expect(seen).toEqual(["https://one.example/", "https://two.example/"]);
  });

  it("does not queue a second timer while one is pending", () => {
    const flush = vi.fn();
    const scheduler = createPresenceScheduler(flush, 3000);
    scheduler.schedule("https://one.example/", "One");
    scheduler.schedule("https://two.example/", "Two");
    expect(vi.getTimerCount()).toBe(1);
    vi.advanceTimersByTime(3000);
    expect(flush).toHaveBeenCalledTimes(1);
  });

  it("cancel drops the pending update and its timer", () => {
    const flush = vi.fn();
    const scheduler = createPresenceScheduler(flush, 3000);
    scheduler.schedule("https://one.example/", "One");
    scheduler.cancel();
    vi.advanceTimersByTime(5000);
    expect(flush).not.toHaveBeenCalled();
    expect(scheduler.peek()).toBeNull();
  });
});
