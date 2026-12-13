import { afterEach, describe, expect, it, vi } from "vitest";

/**
 * Build-time configuration.
 *
 * Plasmo inlines only `PLASMO_PUBLIC_` variables into the bundle. A bare
 * `process.env.SUPABASE_URL` compiled to `undefined`, so a built extension could never
 * carry a Supabase project and sign-in always reported "not configured". These tests
 * pin the names a build actually uses, and the precedence between the publishable key
 * and the legacy anon key.
 */
afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

async function load() {
  vi.resetModules();
  return import("@teamos/config");
}

describe("config", () => {
  it("reads the PLASMO_PUBLIC names that a Plasmo build inlines", async () => {
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_URL", "https://example.supabase.co");
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "sb_publishable_example");
    const config = await load();
    expect(config.SUPABASE_URL).toBe("https://example.supabase.co");
    expect(config.SUPABASE_ANON_KEY).toBe("sb_publishable_example");
    expect(config.SUPABASE_CONFIGURED).toBe(true);
  });

  it("prefers a publishable key over a legacy anon key", async () => {
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_URL", "https://example.supabase.co");
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "sb_publishable_new");
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_ANON_KEY", "eyJlegacy");
    const config = await load();
    expect(config.SUPABASE_ANON_KEY).toBe("sb_publishable_new");
  });

  it("falls back to the unprefixed names for a plain Node run", async () => {
    vi.stubEnv("SUPABASE_URL", "https://example.supabase.co");
    vi.stubEnv("SUPABASE_ANON_KEY", "eyJlegacy");
    const config = await load();
    expect(config.SUPABASE_CONFIGURED).toBe(true);
    expect(config.SUPABASE_ANON_KEY).toBe("eyJlegacy");
  });

  it("is not configured when neither is set", async () => {
    vi.stubEnv("SUPABASE_URL", "");
    vi.stubEnv("SUPABASE_ANON_KEY", "");
    vi.stubEnv("SUPABASE_PUBLISHABLE_KEY", "");
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_URL", "");
    vi.stubEnv("PLASMO_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "");
    const config = await load();
    expect(config.SUPABASE_CONFIGURED).toBe(false);
  });

  it("defaults the API base URL to localhost", async () => {
    const config = await load();
    expect(config.API_BASE_URL).toBe("http://localhost:8000");
    expect(config.WS_BASE_URL).toBe("ws://localhost:8000");
  });
});
