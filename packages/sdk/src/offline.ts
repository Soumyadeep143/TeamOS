/**
 * Offline share queue.
 *
 * A share submitted while the backend is unreachable is kept, not lost. The
 * queue holds the payload plus a timestamp and an attempt count, flushes in the
 * order items were added, and stops at the first failure so a dead backend is not
 * hammered. Storage is injected so the same logic runs against chrome.storage in
 * the extension and an in-memory adapter in tests.
 */
export interface QueuedShare {
  id: string;
  payload: Record<string, unknown>;
  queuedAt: number;
  attempts: number;
  lastError?: string;
}

export interface QueueStorage {
  load(): Promise<QueuedShare[]>;
  save(items: QueuedShare[]): Promise<void>;
}

export interface FlushResult {
  sent: number;
  failed: number;
  remaining: number;
}

export type ShareSender = (payload: Record<string, unknown>) => Promise<unknown>;

export class ShareQueue {
  constructor(
    private storage: QueueStorage,
    private send: ShareSender,
    private now: () => number = () => Date.now()
  ) {}

  async size(): Promise<number> {
    return (await this.storage.load()).length;
  }

  async enqueue(payload: Record<string, unknown>): Promise<QueuedShare> {
    const items = await this.storage.load();
    const item: QueuedShare = {
      id: `queued-${this.now()}-${Math.random().toString(36).slice(2, 8)}`,
      payload,
      queuedAt: this.now(),
      attempts: 0,
    };
    await this.storage.save([...items, item]);
    return item;
  }

  /** Replays queued shares oldest first. A failure stops the run and keeps the item. */
  async flush(): Promise<FlushResult> {
    const items = await this.storage.load();
    if (items.length === 0) return { sent: 0, failed: 0, remaining: 0 };

    const remaining: QueuedShare[] = [];
    let sent = 0;
    let failed = 0;
    let blocked = false;

    for (const item of items) {
      if (blocked) {
        remaining.push(item);
        continue;
      }
      try {
        await this.send(item.payload);
        sent += 1;
      } catch (error) {
        blocked = true;
        failed += 1;
        remaining.push({
          ...item,
          attempts: item.attempts + 1,
          lastError: error instanceof Error ? error.message : String(error),
        });
      }
    }

    await this.storage.save(remaining);
    return { sent, failed, remaining: remaining.length };
  }
}

/** Storage adapter backed by chrome.storage.local, falling back to localStorage. */
export function chromeQueueStorage(key = "teamos.shareQueue"): QueueStorage {
  return {
    async load() {
      try {
        const bag = await chrome.storage.local.get(key);
        return (bag?.[key] as QueuedShare[]) ?? [];
      } catch {
        try {
          return JSON.parse(localStorage.getItem(key) ?? "[]") as QueuedShare[];
        } catch {
          return [];
        }
      }
    },
    async save(items: QueuedShare[]) {
      try {
        await chrome.storage.local.set({ [key]: items });
      } catch {
        try {
          localStorage.setItem(key, JSON.stringify(items));
        } catch {
          // Nothing else to fall back to; the caller still knows the send failed.
        }
      }
    },
  };
}

/** In-memory adapter, for tests and for a runtime without extension storage. */
export function memoryQueueStorage(initial: QueuedShare[] = []): QueueStorage {
  let items = [...initial];
  return {
    async load() {
      return [...items];
    },
    async save(next: QueuedShare[]) {
      items = [...next];
    },
  };
}

/**
 * Decides whether a failed send is worth retrying.
 *
 * A 4xx is the backend answering: the payload is wrong or unauthorised and will
 * fail again, so it must not sit in the queue forever. A network failure, a 5xx
 * or an unknown error is treated as temporary and queued.
 */
export function classifySendError(message: string): "rejected" | "retry" {
  const status = message.match(/\b(\d{3})\b/);
  if (status) {
    const code = Number(status[1]);
    if (code >= 400 && code < 500) return "rejected";
  }
  return "retry";
}
