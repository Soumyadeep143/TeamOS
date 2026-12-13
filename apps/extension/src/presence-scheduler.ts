/**
 * Coalescing for presence updates.
 *
 * The bug this replaces: the old debounce used a boolean guard, so an event that arrived
 * while a flush was already queued was thrown away rather than folded into it. In practice
 * the first event was the browser's own `about:blank` activation, so the real page you
 * switched to was dropped, the queued flush then found nothing sendable, and presence
 * never left the browser at all. The guard now remembers the newest values instead.
 */
export interface PendingActivity {
  url: string;
  title: string;
}

export type TimerHandle = ReturnType<typeof setTimeout>;

export interface PresenceScheduler {
  schedule(url: string, title: string): void;
  cancel(): void;
  peek(): PendingActivity | null;
}

export function createPresenceScheduler(
  flush: (activity: PendingActivity) => void,
  delayMs = 3000
): PresenceScheduler {
  let pending: PendingActivity | null = null;
  let timer: TimerHandle | null = null;

  return {
    schedule(url: string, title: string) {
      pending = { url, title };
      if (timer !== null) return;
      timer = setTimeout(() => {
        timer = null;
        const next = pending;
        pending = null;
        if (next) flush(next);
      }, delayMs);
    },
    cancel() {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
      pending = null;
    },
    peek() {
      return pending;
    }
  };
}
