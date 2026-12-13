/**
 * Duplicate detection for shared context.
 *
 * This is a browser port of apps/backend/app/services/hydra_service.py: text is
 * lowercased, split into word counts, and compared with cosine similarity. The
 * backend flags a duplicate at >= 0.8 and offers merge choices, so the demo uses
 * the same threshold. The backend keeps that interface stable so a real vector
 * store can replace the in-process index without touching callers.
 */
const WORD = /[a-z0-9]+/g;

export type Vector = Map<string, number>;

export function vectorize(text: string): Vector {
  const counts: Vector = new Map();
  const matches = (text || "").toLowerCase().match(WORD) ?? [];
  for (const word of matches) counts.set(word, (counts.get(word) ?? 0) + 1);
  return counts;
}

export function cosineSimilarity(a: Vector, b: Vector): number {
  if (a.size === 0 || b.size === 0) return 0;
  let dot = 0;
  for (const [word, count] of a) {
    const other = b.get(word);
    if (other) dot += count * other;
  }
  let normA = 0;
  for (const value of a.values()) normA += value * value;
  let normB = 0;
  for (const value of b.values()) normB += value * value;
  if (normA === 0 || normB === 0) return 0;
  return dot / (Math.sqrt(normA) * Math.sqrt(normB));
}

export const DUPLICATE_THRESHOLD = 0.8;

export interface Candidate {
  id: string;
  title: string;
  summary: string;
}

export interface DuplicateMatch {
  id: string;
  title: string;
  score: number;
}

export function documentText(title: string, summary: string): string {
  return `${title} ${summary}`.trim();
}

export function findDuplicate(
  text: string,
  candidates: Candidate[],
  threshold: number = DUPLICATE_THRESHOLD
): DuplicateMatch | null {
  const probe = vectorize(text);
  let best: DuplicateMatch | null = null;
  for (const candidate of candidates) {
    const score = cosineSimilarity(probe, vectorize(documentText(candidate.title, candidate.summary)));
    if (score >= threshold && (!best || score > best.score)) {
      best = { id: candidate.id, title: candidate.title, score };
    }
  }
  return best;
}
