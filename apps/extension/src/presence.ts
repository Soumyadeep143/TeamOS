/**
 * Presence text: exactly what leaves the browser for the team view.
 *
 * The product's promise is that presence says where you are working, not what you
 * are reading. So this returns the domain and at most thirty characters of the page
 * title, never the path, the query string, the fragment or any page content. Keeping
 * it in one place with tests is what stops that promise from drifting.
 */
export const TITLE_PREVIEW_LENGTH = 30;

export interface PresenceActivity {
  currentActivity: string;
  domain: string;
}

const UNSUPPORTED_PREFIXES = [
  "chrome://",
  "chrome-extension://",
  "edge://",
  "about:",
  "devtools://",
  "view-source:",
  "chrome-search://"
];

export function isSupportedUrl(url: string | undefined | null): boolean {
  if (!url) return false;
  const lower = url.toLowerCase();
  if (UNSUPPORTED_PREFIXES.some((prefix) => lower.startsWith(prefix))) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function presenceActivity(url: string, title: string | undefined | null): PresenceActivity | null {
  if (!isSupportedUrl(url)) return null;
  const domain = new URL(url).hostname;
  const trimmed = (title ?? "").trim();
  const preview = trimmed.slice(0, TITLE_PREVIEW_LENGTH);
  return {
    domain,
    currentActivity: preview ? `Active on ${domain} (Researching: ${preview})` : `Active on ${domain}`
  };
}
