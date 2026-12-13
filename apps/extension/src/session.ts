import { API_BASE_URL } from "@teamos/config";
import { setSession, type Session } from "@teamos/sdk";

/**
 * Session bootstrap for the side panel.
 *
 * The extension never ships a credential. On start-up it reuses a session from
 * chrome.storage.local, and when that is missing or expired it asks the backend
 * what auth mode it runs:
 *
 * - local mode: the backend mints a development token, which is how a clone of
 *   this repo works against `uvicorn app.main:app` with no extra setup.
 * - supabase mode: the extension needs a Supabase access token. The panel
 *   reports that it needs sign-in rather than pretending to be authenticated;
 *   wiring supabase-js into the panel is the remaining step recorded in
 *   ROADMAP.md.
 */
const STORAGE_KEY = "teamos.session";

interface StoredSession extends Session {
  expiresAt: number;
}

async function readStored(): Promise<StoredSession | null> {
  try {
    const stored = await chrome.storage.local.get(STORAGE_KEY);
    return (stored?.[STORAGE_KEY] as StoredSession) ?? null;
  } catch {
    return null;
  }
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

async function mintLocalToken(): Promise<StoredSession | null> {
  const response = await fetch(`${API_BASE_URL}/auth/dev-token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: "user-1", email: "user-1@teamos.local" }),
  });
  if (!response.ok) return null;
  const body = await response.json();
  const identity = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${body.access_token}` },
  });
  if (!identity.ok) return null;
  const me = await identity.json();
  return {
    accessToken: body.access_token,
    workspaceId: me.workspace_id,
    userId: me.user_id,
    expiresAt: Date.now() + (body.expires_in ?? 3600) * 1000,
  };
}

export interface SessionState {
  ready: boolean;
  error?: string;
}

export async function ensureSession(): Promise<SessionState> {
  const stored = await readStored();
  if (stored && stored.expiresAt > Date.now() + 30_000) {
    setSession(stored);
    return { ready: true };
  }

  let mode = "local";
  try {
    const health = await fetch(`${API_BASE_URL}/`);
    if (health.ok) {
      const body = await health.json();
      mode = body.auth_mode ?? "local";
    }
  } catch {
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

  return {
    ready: false,
    error: "This backend uses Supabase accounts. Sign-in from the panel is not built yet.",
  };
}
