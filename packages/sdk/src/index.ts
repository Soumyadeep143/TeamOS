import { API_BASE_URL, WS_BASE_URL } from "@teamos/config";
import { authHeaders, getSession, socketUrl } from "./session";
import type {
  AIRunResult,
  ChecklistItem,
  KnowledgeGraph,
  Member,
  MemberUpdate,
  Notification,
  ProgressSummary,
  SharedContext,
  Task,
  TaskComment,
  ActivityRecord,
  SavedCollection,
  ApiKeySummary,
  WebhookDeliverySummary,
  WebhookEndpointSummary,
  WebhookKind,
  TaskCreate,
  TaskUpdate,
  TimelineEvent,
  Workspace,
  WorkspaceEvent,
} from "@teamos/types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(init?.headers as Record<string, string> | undefined),
    },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail ?? detail;
    } catch {
      // response had no JSON body
    }
    throw new Error(`${init?.method ?? "GET"} ${path} failed (${response.status}): ${detail}`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// Workspace
export const createWorkspace = (name: string, description?: string) =>
  request<Workspace>("/workspace/create", { method: "POST", body: JSON.stringify({ name, description }) });

export const joinWorkspace = (inviteCode: string) =>
  request<Workspace>("/workspace/join", { method: "POST", body: JSON.stringify({ invite_code: inviteCode }) });

export const getWorkspace = (workspaceId: string) => request<Workspace>(`/workspace/${workspaceId}`);

export const getWorkspaceMembers = (workspaceId: string) =>
  request<Member[]>(`/workspace/${workspaceId}/members`);

// Members / presence
export const listMembers = () => request<Member[]>("/member/");

export const updateMemberPresence = (userId: string, update: MemberUpdate) =>
  request<Member>(`/member/${userId}`, { method: "PATCH", body: JSON.stringify(update) });

// Context feed
export const shareContext = (payload: {
  type: string;
  title: string;
  url?: string;
  text_content?: string;
  metadata?: Record<string, unknown>;
}) => request<SharedContext>("/context/share", { method: "POST", body: JSON.stringify(payload) });

export const getContextFeed = () => request<SharedContext[]>("/context/feed");

export const searchContext = (query: string) =>
  request<SharedContext[]>(`/context/search?q=${encodeURIComponent(query)}`);

// Tasks
export const listTasks = () => request<Task[]>("/task/");

export const createTask = (payload: TaskCreate) =>
  request<Task>("/task/", { method: "POST", body: JSON.stringify(payload) });

export const updateTask = (taskId: string, payload: TaskUpdate) =>
  request<Task>(`/task/${taskId}`, { method: "PATCH", body: JSON.stringify(payload) });

export const getIdentity = () =>
  request<{ user_id: string; email?: string | null; workspace_id: string; role: string }>("/auth/me");

export const updateWorkspace = (workspaceId: string, payload: { name?: string; description?: string }) =>
  request<Workspace>(`/workspace/${workspaceId}`, { method: "PATCH", body: JSON.stringify(payload) });

export const setContextVisibility = (contextId: string, visibility: "workspace" | "private") =>
  request<SharedContext>(`/context/${contextId}/visibility`, {
    method: "PATCH",
    body: JSON.stringify({ visibility })
  });

export const listApiKeys = (workspaceId: string) =>
  request<{ workspace_id: string; count: number; keys: ApiKeySummary[] }>(
    `/workspace/${workspaceId}/api-keys`
  ).then((r) => r.keys);

export const createApiKey = (workspaceId: string, name: string, scopes: string[]) =>
  request<ApiKeySummary & { key: string }>(`/workspace/${workspaceId}/api-keys`, {
    method: "POST",
    body: JSON.stringify({ name, scopes })
  });

export const revokeApiKey = (workspaceId: string, keyId: string) =>
  request<void>(`/workspace/${workspaceId}/api-keys/${keyId}`, { method: "DELETE" });

export const listWebhooks = (workspaceId: string) =>
  request<{ workspace_id: string; count: number; webhooks: WebhookEndpointSummary[] }>(
    `/workspace/${workspaceId}/webhooks`
  ).then((r) => r.webhooks);

export const createWebhook = (
  workspaceId: string,
  payload: { url: string; events: string[]; kind?: WebhookKind }
) =>
  request<WebhookEndpointSummary & { secret: string | null }>(`/workspace/${workspaceId}/webhooks`, {
    method: "POST",
    body: JSON.stringify(payload)
  });

export const setWebhookActive = (workspaceId: string, endpointId: string, active: boolean) =>
  request<WebhookEndpointSummary>(`/workspace/${workspaceId}/webhooks/${endpointId}`, {
    method: "PATCH",
    body: JSON.stringify({ active })
  });

export const rotateWebhookSecret = (workspaceId: string, endpointId: string) =>
  request<WebhookEndpointSummary & { secret: string }>(
    `/workspace/${workspaceId}/webhooks/${endpointId}/rotate`,
    { method: "POST" }
  );

export const deleteWebhook = (workspaceId: string, endpointId: string) =>
  request<void>(`/workspace/${workspaceId}/webhooks/${endpointId}`, { method: "DELETE" });

export const listWebhookDeliveries = (workspaceId: string, limit = 20) =>
  request<{ workspace_id: string; count: number; deliveries: WebhookDeliverySummary[] }>(
    `/workspace/${workspaceId}/webhooks/deliveries?limit=${limit}`
  ).then((r) => r.deliveries);

export const listSaved = () =>
  request<{ workspace_id: string; total: number; collections: SavedCollection[] }>("/saved/").then((r) => r.collections);

export const saveItem = (contextId: string, label?: string) =>
  request<{ saved_id: string; label: string | null }>(`/saved/${contextId}`, {
    method: "POST",
    body: JSON.stringify({ label: label ?? null })
  });

export const unsaveItem = (contextId: string) =>
  request<void>(`/saved/${contextId}`, { method: "DELETE" });

// Comments and activity
export const listComments = (taskId: string) =>
  request<{ task_id: string; count: number; comments: TaskComment[] }>(`/task/${taskId}/comments`).then((r) => r.comments);

export const addComment = (taskId: string, body: string) =>
  request<TaskComment>(`/task/${taskId}/comments`, { method: "POST", body: JSON.stringify({ body }) });

export const listActivity = () =>
  request<{ workspace_id: string; count: number; records: ActivityRecord[] }>("/activity/").then((r) => r.records);

// Progress / timeline
export const getProgress = () => request<ProgressSummary>("/progress/");

export const getTimeline = (userId?: string) =>
  request<TimelineEvent[]>(`/timeline/${userId ? `?user_id=${encodeURIComponent(userId)}` : ""}`);

// Notifications
export const listNotifications = () =>
  request<{ notifications: Notification[] }>("/notification/").then((r) => r.notifications);

export const markNotificationRead = (notificationId: string) =>
  request<Notification>(`/notification/${notificationId}/read`, { method: "POST" });

// AI
export const runAI = (prompt: string) =>
  request<AIRunResult>("/ai/run", { method: "POST", body: JSON.stringify({ prompt }) });

export const getKnowledgeGraph = () => request<KnowledgeGraph>("/ai/knowledge-graph", { method: "POST" });

/**
 * Opens the live workspace WebSocket (presence/context/task/notification events).
 * Caller owns the returned socket's lifecycle (close it on unmount).
 */
export interface SocketOptions {
  onStatusChange?: (status: "connecting" | "open" | "closed" | "error") => void;
  /** Called after a dropped socket reconnects, so the caller can refetch state it missed. */
  onResync?: () => void;
}

/**
 * Opens the workspace event stream and keeps it open.
 *
 * The token rides as a query parameter because the browser WebSocket API cannot
 * set headers; the backend verifies it before accepting the connection. On a
 * drop the socket reconnects with exponential backoff (1s, 2s, 4s, capped at
 * 30s) and fires onResync so the caller refetches anything missed while offline.
 */
export function connectWorkspaceSocket(
  workspaceId: string,
  onEvent: (message: WorkspaceEvent) => void,
  options: SocketOptions = {}
): { close: () => void } {
  let socket: WebSocket | null = null;
  let closedByCaller = false;
  let attempt = 0;
  let timer: ReturnType<typeof setTimeout> | null = null;

  const connect = () => {
    const session = getSession();
    if (!session) {
      options.onStatusChange?.("error");
      return;
    }
    options.onStatusChange?.("connecting");
    socket = new WebSocket(socketUrl(WS_BASE_URL, workspaceId, session.accessToken));

    socket.onopen = () => {
      const reconnected = attempt > 0;
      attempt = 0;
      options.onStatusChange?.("open");
      if (reconnected) options.onResync?.();
    };
    socket.onclose = () => {
      options.onStatusChange?.("closed");
      if (closedByCaller) return;
      const delay = Math.min(30_000, 1000 * 2 ** attempt);
      attempt += 1;
      timer = setTimeout(connect, delay);
    };
    socket.onerror = () => options.onStatusChange?.("error");
    socket.onmessage = (event) => {
      try {
        onEvent(JSON.parse(event.data));
      } catch {
        // ignore malformed frames
      }
    };
  };

  connect();

  return {
    close: () => {
      closedByCaller = true;
      if (timer) clearTimeout(timer);
      socket?.close();
    },
  };
}

export { authHeaders, getSession, isExpired, setSession, socketUrl } from "./session";
export type { Session } from "./session";

export { ShareQueue, chromeQueueStorage, classifySendError, memoryQueueStorage } from "./offline";
export type { FlushResult, QueueStorage, QueuedShare, ShareSender } from "./offline";
