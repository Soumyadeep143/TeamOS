/**
 * How an API key is described to the person who owns it.
 *
 * Two things here are deliberate. Scopes are never shown as the bare words read and write,
 * because those describe the mechanism rather than the consequence; each scope carries the
 * sentence a person needs in order to choose it. And "last used" is a sentence rather than a
 * timestamp, because "never used" is the fact that should prompt a revocation and a date does
 * not say it out loud.
 */
import type { ApiKeySummary } from "@teamos/types";

export const STALE_AFTER_DAYS = 30;

export const SCOPE_CONSEQUENCES: Record<string, string> = {
  read: "can read everything in this workspace",
  write: "can change and delete everything in this workspace"
};

const DAY = 86_400_000;

export function describeLastUsed(lastUsedAt: string | null | undefined, now: Date = new Date()): string {
  if (!lastUsedAt) return "never used";
  const used = new Date(lastUsedAt);
  const days = Math.floor((now.getTime() - used.getTime()) / DAY);
  if (Number.isNaN(days)) return "never used";
  if (days <= 0) {
    const hours = Math.floor((now.getTime() - used.getTime()) / 3_600_000);
    if (hours <= 0) return "last used in the last hour";
    return `last used ${hours} hour${hours === 1 ? "" : "s"} ago`;
  }
  if (days === 1) return "last used yesterday";
  return `last used ${days} days ago`;
}

/** A key worth revoking: never used, or unused for a month. */
export function isStale(key: Pick<ApiKeySummary, "last_used_at">, now: Date = new Date()): boolean {
  if (!key.last_used_at) return true;
  const used = new Date(key.last_used_at);
  if (Number.isNaN(used.getTime())) return true;
  return (now.getTime() - used.getTime()) / DAY >= STALE_AFTER_DAYS;
}

export function scopeSummary(scopes: string[]): string {
  if (scopes.length === 0) return "no scopes";
  return scopes.map((scope) => SCOPE_CONSEQUENCES[scope] ?? scope).join(", and ");
}

/**
 * The sentence shown at the second step of revoking. It names the key and says what stops
 * working, because "are you sure" is not information.
 */
export function revokeWarning(key: Pick<ApiKeySummary, "name" | "scopes">): string {
  return `Scripts using "${key.name}" (${key.scopes.join(", ")}) will start failing immediately. You can mint a replacement in this panel, but the old key will not work again.`;
}

/** The create form cannot submit without a name and at least one chosen scope. */
export function canCreateKey(name: string, scopes: string[]): boolean {
  return name.trim().length > 0 && scopes.length > 0;
}
