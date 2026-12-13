/**
 * Presence text: exactly what leaves the browser for the team view.
 *
 * The product's promise is that presence says where you are working, not what you are
 * reading. An earlier version appended the first thirty characters of the page title,
 * which is the wrong default for a workspace tool: on a bank statement, a medical portal
 * or a private message thread the title is the most sensitive string on the page. So this
 * sends the domain and nothing else. Keeping it in one place with tests is what stops
 * that promise from drifting.
 */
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

export function presenceActivity(url: string): PresenceActivity | null {
  if (!isSupportedUrl(url)) return null;
  const domain = new URL(url).hostname;
  return { domain, currentActivity: `Active on ${domain}` };
}
