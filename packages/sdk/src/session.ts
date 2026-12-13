/**
 * Session state for every SDK call.
 *
 * The access token is never bundled into the extension. It is handed to this
 * module at runtime by the host (the side panel bootstraps it), kept in memory,
 * and attached as a Bearer header. The workspace id travels in X-Workspace-Id so
 * the backend can authorise against the workspace the panel is actually showing.
 */
export interface Session {
  accessToken: string;
  workspaceId: string;
  userId?: string;
  /** Epoch milliseconds. A token past this point is refreshed before use. */
  expiresAt?: number;
}

let current: Session | null = null;

export function setSession(session: Session | null): void {
  current = session;
}

export function getSession(): Session | null {
  return current;
}

export function isExpired(session: Session | null, skewMs = 30_000): boolean {
  if (!session?.expiresAt) return false;
  return Date.now() + skewMs >= session.expiresAt;
}

export function authHeaders(): Record<string, string> {
  if (!current) return {};
  return {
    Authorization: `Bearer ${current.accessToken}`,
    "X-Workspace-Id": current.workspaceId,
  };
}

export function socketUrl(baseUrl: string, workspaceId: string, token: string): string {
  const query = `token=${encodeURIComponent(token)}`;
  return `${baseUrl}/ws/${encodeURIComponent(workspaceId)}?${query}`;
}
