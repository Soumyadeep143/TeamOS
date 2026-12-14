/**
 * What a duplicate notification means, said plainly.
 *
 * The backend flags a share when its cosine similarity to an existing item in the same
 * workspace crosses 0.8. That is a similarity check, not a verdict: it can be right about
 * two copies of the same page and wrong about two different pages that share a template.
 * The panel says which item matched, how similar, and by whom, and states the threshold,
 * so the reader can judge it instead of being told what to think.
 */
import type { Notification } from "@teamos/types";

export const DUPLICATE_THRESHOLD = 0.8;

export interface DuplicateExplanation {
  matchedTitle: string;
  author: string;
  percent: number;
  /** One line a person can read without knowing what cosine similarity is. */
  summary: string;
  /** The limit of the check, always shown with it. */
  caveat: string;
}

function asNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() !== "" && Number.isFinite(Number(value))) return Number(value);
  return null;
}

export function duplicateExplanation(notification: Notification): DuplicateExplanation | null {
  if (notification.type !== "duplicate_found") return null;
  const data = notification.data ?? {};
  const rawScore = asNumber(data.similarity_score);
  // A score of 1 is a fraction; a score of 87 is a percentage. Both have been seen.
  const fraction = rawScore === null ? null : rawScore > 1 ? rawScore / 100 : rawScore;
  const percent = fraction === null ? null : Math.round(fraction * 100);

  const matchedTitle = typeof data.matched_title === "string" && data.matched_title.trim() ? data.matched_title : "an earlier item";
  const author = typeof data.created_by === "string" && data.created_by.trim() ? data.created_by : "a teammate";

  return {
    matchedTitle,
    author,
    percent: percent ?? 0,
    summary:
      percent === null
        ? `This looks similar to "${matchedTitle}", shared by ${author}.`
        : `This looks ${percent}% similar to "${matchedTitle}", shared by ${author}.`,
    caveat: `A similarity check at the ${Math.round(DUPLICATE_THRESHOLD * 100)}% threshold, not a verdict. Two different pages can match on a shared template.`
  };
}

export function notificationTitle(notification: Notification): string {
  switch (notification.type) {
    case "duplicate_found":
      return "Possible duplicate";
    case "task_assigned":
      return "Task assigned";
    default:
      return notification.type.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  }
}
