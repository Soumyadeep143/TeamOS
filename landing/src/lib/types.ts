export type MemberStatus = "online" | "busy" | "idle";

export interface Member {
  id: string;
  name: string;
  initials: string;
  role: string;
  status: MemberStatus;
  activity: string;
}

export type ContextType = "page" | "highlight" | "document";

export interface ContextItem {
  id: string;
  type: ContextType;
  title: string;
  url?: string;
  summary: string;
  authorId: string;
  createdAt: number;
  mentions: number;
  contributors: string[];
}

export interface ChecklistItem {
  title: string;
  completed: boolean;
}

export interface Task {
  id: string;
  title: string;
  assignee: string;
  checklist: ChecklistItem[];
}
