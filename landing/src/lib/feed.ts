import type { ContextItem } from "./types";

export interface FeedFilter {
  memberId: string | null;
  query: string;
}

export function sortFeed(items: ContextItem[]): ContextItem[] {
  return [...items].sort((a, b) => b.createdAt - a.createdAt);
}

export function addItem(items: ContextItem[], item: ContextItem): ContextItem[] {
  return sortFeed([...items, item]);
}

/** Merging a duplicate keeps one record and credits every member who surfaced it. */
export function mergeInto(items: ContextItem[], targetId: string, contributorId: string): ContextItem[] {
  return sortFeed(
    items.map((item) =>
      item.id === targetId
        ? {
            ...item,
            mentions: item.mentions + 1,
            contributors: item.contributors.includes(contributorId)
              ? item.contributors
              : [...item.contributors, contributorId]
          }
        : item
    )
  );
}

export function filterFeed(items: ContextItem[], filter: FeedFilter): ContextItem[] {
  const query = filter.query.trim().toLowerCase();
  return items.filter((item) => {
    if (filter.memberId && !item.contributors.includes(filter.memberId)) return false;
    if (!query) return true;
    return (
      item.title.toLowerCase().includes(query) ||
      item.summary.toLowerCase().includes(query) ||
      (item.url ?? "").toLowerCase().includes(query)
    );
  });
}

export function relativeTime(from: number, now: number): string {
  const seconds = Math.max(0, Math.round((now - from) / 1000));
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}
