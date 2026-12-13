import { beforeAll, describe, expect, it } from "vitest";

/**
 * The real project, without a real account.
 *
 * Runs only when SUPABASE_URL and a client key are in the environment, because it
 * calls Supabase over the network. What it proves: our request shape is accepted by
 * the project, and our error mapping reports what Supabase actually said.
 *
 * What it does not prove, and cannot without a user: that a successful sign-in
 * returns a session, and that our backend accepts the token from it. Those stay
 * unproven until there is an account.
 *
 * It writes nothing. A password grant against an address that does not exist is
 * evaluated and refused; no row is created.
 */
const url = process.env.SUPABASE_URL ?? "";
const key = process.env.SUPABASE_PUBLISHABLE_KEY ?? process.env.SUPABASE_ANON_KEY ?? "";
const live = Boolean(url && key);

const describeLive = live ? describe : describe.skip;

let auth: typeof import("../src/supabase-auth");

beforeAll(async () => {
  if (!live) return;
  process.env.SUPABASE_URL = url;
  process.env.SUPABASE_PUBLISHABLE_KEY = key;
  auth = await import("../src/supabase-auth");
});

describeLive("live project", () => {
  it("accepts the client key and refuses an account that does not exist", async () => {
    expect(auth.isSupabaseConfigured()).toBe(true);
    const email = `nobody-${Date.now().toString(36)}@example.com`;
    await expect(auth.signInWithPassword(email, "not-a-real-password-123")).rejects.toMatchObject({
      name: "SupabaseAuthError",
      message: expect.stringContaining("Invalid login credentials")
    });
  });

  it("surfaces a rejected key as a key problem, not as bad credentials", async () => {
    // Supabase answers 401 with "Invalid API key" when the apikey is wrong. Our client
    // must pass that through, so a misconfigured build does not look like a wrong
    // password. Exercised against a stubbed response because the key is read once at
    // module load; the live project's own answer for a bad key was checked by hand.
    const { vi } = await import("vitest");
    const stub = vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ msg: "Invalid API key" }), { status: 401 }))
    );
    try {
      await expect(auth.signInWithPassword("nobody@example.com", "irrelevant")).rejects.toThrow(
        /Sign-in failed: Invalid API key/
      );
    } finally {
      stub.mockRestore?.();
      vi.unstubAllGlobals();
    }
  });

  it("refuses to read workspace tables with the client key", async () => {
    // The privilege layer, checked from the client side: anon holds nothing.
    const response = await fetch(`${url}/rest/v1/tasks?select=*`, { headers: { apikey: key } });
    expect([401, 403]).toContain(response.status);
    const body = await response.text();
    expect(body.toLowerCase()).toMatch(/permission denied|jwt|api key/);
  });
});
