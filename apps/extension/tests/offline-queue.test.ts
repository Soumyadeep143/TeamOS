import { describe, expect, it, vi } from "vitest";
import {
  classifySendError,
  memoryQueueStorage,
  ShareQueue,
  type QueuedShare,
} from "../../../packages/sdk/src/offline";

const payload = (title: string) => ({ type: "page", title, url: `https://example.com/${title}` });

function queueWith(
  sender: (p: Record<string, unknown>) => Promise<unknown>,
  initial: QueuedShare[] = []
) {
  const storage = memoryQueueStorage(initial);
  const queue = new ShareQueue(storage, sender, () => 1_700_000_000_000);
  return { storage, queue };
}

describe("ShareQueue", () => {
  it("persists an enqueued share with an attempt count of zero", async () => {
    const { storage, queue } = queueWith(async () => undefined);
    const item = await queue.enqueue(payload("a"));
    const stored = await storage.load();
    expect(stored).toHaveLength(1);
    expect(stored[0].id).toBe(item.id);
    expect(stored[0].attempts).toBe(0);
    expect(await queue.size()).toBe(1);
  });

  it("sends queued shares in the order they were added and clears them", async () => {
    const sent: string[] = [];
    const { queue, storage } = queueWith(async (p) => {
      sent.push(String(p.title));
    });
    await queue.enqueue(payload("first"));
    await queue.enqueue(payload("second"));

    const result = await queue.flush();

    expect(sent).toEqual(["first", "second"]);
    expect(result).toEqual({ sent: 2, failed: 0, remaining: 0 });
    expect(await storage.load()).toEqual([]);
  });

  it("keeps a failed share, records the error and stops the run", async () => {
    const send = vi.fn().mockRejectedValueOnce(new Error("POST /context/share failed (503): unavailable"));
    const { queue, storage } = queueWith(send);
    await queue.enqueue(payload("a"));
    await queue.enqueue(payload("b"));

    const result = await queue.flush();

    expect(result.sent).toBe(0);
    expect(result.failed).toBe(1);
    expect(result.remaining).toBe(2);
    expect(send).toHaveBeenCalledTimes(1);
    const stored = await storage.load();
    expect(stored[0].attempts).toBe(1);
    expect(stored[0].lastError).toContain("503");
  });

  it("keeps the tail of the queue after a partial success", async () => {
    const send = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error("network down"));
    const { queue, storage } = queueWith(send);
    await queue.enqueue(payload("a"));
    await queue.enqueue(payload("b"));
    await queue.enqueue(payload("c"));

    const result = await queue.flush();

    expect(result).toEqual({ sent: 1, failed: 1, remaining: 2 });
    expect((await storage.load()).map((item) => item.payload.title)).toEqual(["b", "c"]);
  });

  it("does nothing when the queue is empty", async () => {
    const send = vi.fn();
    const { queue } = queueWith(send);
    expect(await queue.flush()).toEqual({ sent: 0, failed: 0, remaining: 0 });
    expect(send).not.toHaveBeenCalled();
  });

  it("drains on a later flush once the backend is back", async () => {
    const send = vi.fn().mockRejectedValueOnce(new Error("network down")).mockResolvedValue(undefined);
    const { queue } = queueWith(send);
    await queue.enqueue(payload("a"));

    expect((await queue.flush()).remaining).toBe(1);
    expect((await queue.flush()).remaining).toBe(0);
  });
});

describe("classifySendError", () => {
  it("treats a 4xx as a refusal that must not be retried", () => {
    expect(classifySendError("POST /context/share failed (400): bad title")).toBe("rejected");
    expect(classifySendError("POST /context/share failed (401): Authentication required")).toBe("rejected");
    expect(classifySendError("POST /context/share failed (403): not a member")).toBe("rejected");
  });

  it("treats a network failure or a 5xx as retryable", () => {
    expect(classifySendError("Failed to fetch")).toBe("retry");
    expect(classifySendError("POST /context/share failed (503): unavailable")).toBe("retry");
    expect(classifySendError("POST /context/share failed (500): boom")).toBe("retry");
  });
});
