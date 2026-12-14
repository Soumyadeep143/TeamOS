import { API_BASE_URL } from "@teamos/config";
import { setSession, type Session } from "@teamos/sdk";
import { isSupabaseConfigured, refreshSupabaseSession, signInWithPassword } from "./supabase-auth";

/**
 * Session bootstrap for the side panel.
 *
 * The extension never ships a credential. On start-up it reuses a session from
 * chrome.storage.local and refreshes it when it has expired. With nothing stored
 * it asks the backend which auth mode it runs:
 *
 * - local mode: the backend mints a development token for loopback clients, which
 *   is how a clone works against `uvicorn app.main:app` with no extra setup.
 * - supabase mode: the panel shows a sign-in form and posts to Supabase Auth,
 *   then resolves the user's workspace from `/auth/me`.
 */
const STORAGE_KEY = "teamos.session";

interface StoredSession extends Session {
  expiresAt: number;
  refreshToken?: string;
}

export interface SessionState {
  ready: boolean;
  needsSignIn?: boolean;
  error?: string;
}

async function readStored(): Promise<StoredSession | null> {
  try {
    const stored = await chrome.storage.local.get(STORAGE_KEY);
    return (stored?.[STORAGE_KEY] as StoredSession) ?? null;
  } catch {
    return null;
  }
}

/** The stored session, for a view that needs to know who is signed in. */
export async function readStoredSession(): Promise<StoredSession | null> {
  return readStored();
}

async function writeStored(session: StoredSession): Promise<void> {
  try {
    await chrome.storage.local.set({ [STORAGE_KEY]: session });
  } catch {
    // Storage may be unavailable; the in-memory session still works for this run.
  }
}

export async function clearSession(): Promise<void> {
  setSession(null);
  try {
    await chrome.storage.local.remove(STORAGE_KEY);
  } catch {
    // ignore
  }
}

async function resolveWorkspace(accessToken: string): Promise<{ workspaceId: string; userId: string } | null> {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) return null;
  const me = await response.json();
  return { workspaceId: me.workspace_id, userId: me.user_id };
}

async function mintLocalToken(): Promise<StoredSession | null> {
  const response = await fetch(`${API_BASE_URL}/auth/dev-token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: "user-1", email: "user-1@teamos.local" }),
  });
  if (!response.ok) return null;
  const body = await response.json();
  const identity = await resolveWorkspace(body.access_token);
  if (!identity) return null;
  return {
    accessToken: body.access_token,
    workspaceId: identity.workspaceId,
    userId: identity.userId,
    expiresAt: Date.now() + (body.expires_in ?? 3600) * 1000,
  };
}

async function backendMode(): Promise<string | null> {
  try {
    const health = await fetch(`${API_BASE_URL}/`);
    if (!health.ok) return null;
    const body = await health.json();
    return body.auth_mode ?? "local";
  } catch {
    return null;
  }
}

export async function ensureSession(): Promise<SessionState> {
  const stored = await readStored();

  if (stored && stored.expiresAt > Date.now() + 30_000) {
    setSession(stored);
    return { ready: true };
  }

  if (stored?.refreshToken) {
    try {
      const refreshed = await refreshSupabaseSession(stored.refreshToken);
      const identity = await resolveWorkspace(refreshed.accessToken);
      if (identity) {
        const session: StoredSession = {
          accessToken: refreshed.accessToken,
          refreshToken: refreshed.refreshToken,
          workspaceId: identity.workspaceId,
          userId: identity.userId,
          expiresAt: refreshed.expiresAt,
        };
        await writeStored(session);
        setSession(session);
        return { ready: true };
      }
    } catch {
      // Fall through to a fresh sign-in below.
    }
  }

  const mode = await backendMode();
  if (mode === null) {
    return { ready: false, error: "The TeamOS backend is not reachable. Start it and reopen the panel." };
  }

  if (mode === "local") {
    const session = await mintLocalToken();
    if (!session) {
      return { ready: false, error: "Could not start a local session. Check the backend logs." };
    }
    await writeStored(session);
    setSession(session);
    return { ready: true };
  }

  if (!isSupabaseConfigured()) {
    return {
      ready: false,
      error:
        "This backend uses Supabase accounts, but this build has no Supabase URL or client key, so sign-in cannot start.",
    };
  }
  return { ready: false, needsSignIn: true };
}

/** Signs in against Supabase Auth and loads the workspace the account belongs to. */
export async function signIn(email: string, password: string): Promise<SessionState> {
  try {
    const supabaseSession = await signInWithPassword(email, password);
    const identity = await resolveWorkspace(supabaseSession.accessToken);
    if (!identity) {
      return {
        ready: false,
        needsSignIn: true,
        error: "Signed in, but this account is not a member of any workspace.",
      };
    }
    const session: StoredSession = {
      accessToken: supabaseSession.accessToken,
      refreshToken: supabaseSession.refreshToken,
      workspaceId: identity.workspaceId,
      userId: identity.userId,
      expiresAt: supabaseSession.expiresAt,
    };
    await writeStored(session);
    setSession(session);
    return { ready: true };
  } catch (error) {
    return {
      ready: false,
      needsSignIn: true,
      error: error instanceof Error ? error.message : "Sign-in failed.",
    };
  }
}
