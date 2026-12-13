import { SUPABASE_ANON_KEY, SUPABASE_CONFIGURED, SUPABASE_URL } from "@teamos/config";

/**
 * Sign-in against Supabase Auth.
 *
 * Uses the GoTrue REST endpoints directly rather than bundling supabase-js: the
 * panel needs two calls (password grant, refresh) and nothing else. The anon key
 * is a public client key. Passwords are posted straight to Supabase and never
 * stored; only the returned tokens are kept.
 *
 * The password grant is the simplest flow that works inside a side panel. For a
 * public release, prefer an OAuth provider or a magic link: it removes password
 * handling from the extension entirely. That choice is recorded in
 * SECURITY_REVIEW.md and ROADMAP.md.
 */
export interface SupabaseSession {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  userId: string;
  email?: string;
}

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user?: { id: string; email?: string };
}

export class SupabaseAuthError extends Error {}

function requireConfig(): void {
  if (!SUPABASE_CONFIGURED) {
    throw new SupabaseAuthError(
      "Supabase is not configured in this build. Set SUPABASE_URL and SUPABASE_ANON_KEY."
    );
  }
}

async function tokenRequest(path: string, body: Record<string, unknown>): Promise<SupabaseSession> {
  requireConfig();
  const response = await fetch(`${SUPABASE_URL}/auth/v1/${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      apikey: SUPABASE_ANON_KEY,
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = `${response.status}`;
    try {
      const payload = await response.json();
      detail = payload.error_description ?? payload.msg ?? payload.error ?? detail;
    } catch {
      // keep the status code
    }
    throw new SupabaseAuthError(`Sign-in failed: ${detail}`);
  }
  const payload = (await response.json()) as TokenResponse;
  return {
    accessToken: payload.access_token,
    refreshToken: payload.refresh_token,
    expiresAt: Date.now() + (payload.expires_in ?? 3600) * 1000,
    userId: payload.user?.id ?? "",
    email: payload.user?.email,
  };
}

export function signInWithPassword(email: string, password: string): Promise<SupabaseSession> {
  return tokenRequest("token?grant_type=password", { email, password });
}

export function refreshSupabaseSession(refreshToken: string): Promise<SupabaseSession> {
  return tokenRequest("token?grant_type=refresh_token", { refresh_token: refreshToken });
}

export function isSupabaseConfigured(): boolean {
  return SUPABASE_CONFIGURED;
}
