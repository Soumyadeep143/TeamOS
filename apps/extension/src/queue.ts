import { chromeQueueStorage, classifySendError, shareContext, ShareQueue } from "@teamos/sdk";

/**
 * The queue the panel writes to when a share cannot reach the backend.
 *
 * The sender is the same `shareContext` the online path uses, so a replayed item
 * goes through exactly the same validation and duplicate check it would have on
 * the first attempt.
 */
export const shareQueue = new ShareQueue(
  chromeQueueStorage(),
  (payload) => shareContext(payload as Parameters<typeof shareContext>[0])
);

export interface ShareOutcome {
  delivered: boolean;
  queued: boolean;
  error?: string;
}

/** Tries the network first; falls back to the queue when the request cannot be made. */
export async function shareOrQueue(payload: Record<string, unknown>): Promise<ShareOutcome> {
  try {
    await shareContext(payload as Parameters<typeof shareContext>[0]);
    return { delivered: true, queued: false };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    if (classifySendError(message) === "rejected") {
      // The backend answered and refused: retrying would fail the same way.
      return { delivered: false, queued: false, error: message };
    }
    await shareQueue.enqueue(payload);
    return { delivered: false, queued: true, error: message };
  }
}

export async function flushShareQueue(): Promise<number> {
  const result = await shareQueue.flush();
  return result.remaining;
}
