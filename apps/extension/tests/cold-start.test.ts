import { describe, expect, it } from "vitest";
import {
  BASE_RETRY_DELAY_MS,
  COLD_START_HINT,
  coldStartStatus,
  MAX_RETRY_DELAY_MS,
  retryDelayMs,
} from "../src/cold-start";

describe("retryDelayMs", () => {
  it("backs off from 2s and doubles", () => {
    expect(retryDelayMs(1)).toBe(2000);
    expect(retryDelayMs(2)).toBe(4000);
    expect(retryDelayMs(3)).toBe(8000);
    expect(retryDelayMs(4)).toBe(16000);
  });

  it("caps at 30s so a long outage does not stop retrying", () => {
    expect(retryDelayMs(5)).toBe(MAX_RETRY_DELAY_MS);
    expect(retryDelayMs(20)).toBe(MAX_RETRY_DELAY_MS);
  });

  it("treats nonsense attempts as the first attempt", () => {
    expect(retryDelayMs(0)).toBe(BASE_RETRY_DELAY_MS);
    expect(retryDelayMs(-3)).toBe(BASE_RETRY_DELAY_MS);
  });
});

describe("coldStartStatus", () => {
  it("names the attempt, the elapsed wait and the next retry", () => {
    const status = coldStartStatus(2, 12_400);
    expect(status.label).toContain("attempt 2");
    expect(status.detail).toContain("Waited 12s");
    expect(status.detail).toContain("Retrying in 4s");
  });

  it("says a sleeping instance takes about a minute", () => {
    expect(coldStartStatus(1, 0).detail).toMatch(/about a minute/);
  });

  it("never claims the request succeeded", () => {
    const text = `${coldStartStatus(3, 30_000).label} ${coldStartStatus(3, 30_000).detail}`;
    expect(text.toLowerCase()).not.toContain("connected");
    expect(text.toLowerCase()).not.toContain("ready");
  });
});

describe("COLD_START_HINT", () => {
  it("names the free instance, the sleep window and the wake time", () => {
    expect(COLD_START_HINT).toMatch(/free Render instance/);
    expect(COLD_START_HINT).toMatch(/15 minutes/);
    expect(COLD_START_HINT).toMatch(/about a minute/);
  });

  it("says the service is not kept warm on purpose", () => {
    expect(COLD_START_HINT).toMatch(/not kept warm/i);
    expect(COLD_START_HINT).toMatch(/allowance/);
  });
});
