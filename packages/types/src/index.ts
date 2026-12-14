// Mirrors apps/backend/app/schemas/*.py and the service-layer response shapes.
// Keep these in sync with the Pydantic models — they are the source of truth.

export interface MemberAvailability {
  day: string;
  start_time: string;
  end_time: string;
}

export type MemberStatus = "online" | "offline" | "idle" | "busy";

export interface Member {
  user_id: string;
  display_name: string;
  status: MemberStatus;
  current_activity?: string | null;
  availability: MemberAvailability[];
  progress: number;
}

export interface MemberUpdate {
  display_name?: string;
  status?: MemberStatus;
  current_activity?: string;
  availability?: MemberAvailability[];
  progress?: number;
}

export interface Workspace {
  workspace_id: string;
  name: string;
  description?: string | null;
  created_at: string;
  members: string[];
  projects: string[];
}

export interface WorkspaceCreate {
  name: string;
  description?: string;
}

export type ContextType = "page" | "document" | "highlight";

export interface ContextShare {
  type: ContextType;
  title: string;
  url?: string;
  text_content?: string;
  metadata?: Record<string, unknown>;
}

export interface SharedContext {
  context_id: string;
  type: ContextType;
  title: string;
  url?: string | null;
  summary?: string | null;
  created_by: string;
  /** 'workspace' (every member) or 'private' (the author and workspace admins). */
  visibility?: "workspace" | "private";
  created_at: string;
  metadata?: Record<string, unknown>;
}

export interface ChecklistItem {
  title: string;
  completed: boolean;
}

export type TaskStatus = "todo" | "in-progress" | "completed";

export interface Task {
  task_id: string;
  title: string;
  assignee?: string | null;
  status: TaskStatus;
  progress: number;
  checklist: ChecklistItem[];
  /** ISO date, YYYY-MM-DD, or null when none was set. */
  due_date?: string | null;
  /** Computed by the backend from the due date and the status. Never sent by the client. */
  overdue?: boolean;
}

export type WebhookKind = "signed" | "slack";

export interface WebhookEndpointSummary {
  endpoint_id: string;
  workspace_id: string;
  url: string;
  events: string[];
  kind: WebhookKind;
  active: boolean;
  created_by: string;
  created_at: string;
}

export interface WebhookDeliverySummary {
  delivery_id: string;
  endpoint_id: string;
  event: string;
  status: "pending" | "delivered" | "failed";
  attempts: number;
  last_error: string | null;
  created_at: string;
  delivered_at: string | null;
}

export interface ApiKeySummary {
  key_id: string;
  workspace_id: string;
  name: string;
  prefix: string;
  scopes: string[];
  created_by: string;
  created_at: string;
  last_used_at: string | null;
  revoked: boolean;
}

export interface SavedItem extends SharedContext {
  saved_id: string;
  saved_at: string;
}

export interface SavedCollection {
  label: string;
  count: number;
  items: SavedItem[];
}

export interface TaskComment {
  comment_id: string;
  workspace_id: string;
  task_id: string;
  author_id: string;
  body: string;
  created_at: string;
}

export interface ActivityRecord {
  at: number;
  action: string;
  workspace_id: string;
  actor: string;
  target?: string | null;
  detail: Record<string, unknown>;
}

export interface TaskCreate {
  title: string;
  assignee?: string;
  checklist?: ChecklistItem[];
  due_date?: string | null;
}

export interface TaskUpdate {
  title?: string;
  assignee?: string;
  status?: TaskStatus;
  progress?: number;
  due_date?: string | null;
  checklist?: ChecklistItem[];
}

export interface ProgressSummary {
  sprint_progress: number;
  total_tasks: number;
  completed_tasks: number;
  individual_progress?: Record<string, number>;
}

export interface TimelineEvent {
  event_id: string;
  timestamp: string;
  user: string;
  user_id: string;
  type: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface Notification {
  notification_id: string;
  type: string;
  message: string;
  data: Record<string, unknown>;
  read: boolean;
  created_at: string;
}

export interface GraphNode {
  id: string;
  type: string;
  label: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation: string;
}

export interface KnowledgeGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface AIRunResult {
  status: "completed" | "unavailable" | string;
  prompt?: string;
  plan?: Record<string, unknown>;
  visits?: Array<Record<string, unknown>>;
  summary?: string;
  summary_source?: string;
  message?: string;
}

// WebSocket event names emitted over /ws/{workspace_id} — see apps/backend/app/websocket.
export type WorkspaceEventName =
  | "USER_ACTIVE" | "USER_IDLE" | "USER_BUSY" | "USER_LEFT"
  | "PAGE_SHARED" | "DOCUMENT_SHARED" | "HIGHLIGHT_SHARED" | "NEW_CONTEXT"
  | "AI_STARTED" | "AI_PROGRESS" | "AI_COMPLETED" | "AI_FAILED"
  | "TASK_CREATED" | "TASK_UPDATED" | "TASK_COMPLETED" | "PROGRESS_UPDATED"
  | "DUPLICATE_FOUND" | "SUMMARY_READY" | "MENTION";

export interface WorkspaceEvent<T = unknown> {
  event: WorkspaceEventName | string;
  data: T;
}
