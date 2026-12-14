import React, { useCallback, useEffect, useState } from "react";
import { getContextFeed, listSaved, saveItem, setContextVisibility, unsaveItem } from "@teamos/sdk";
import { readStoredSession } from "../session";
import { flushShareQueue, shareOrQueue, shareQueue } from "../queue";
import type { SavedCollection, SharedContext } from "@teamos/types";
import { useWorkspaceSocket } from "../hooks/useWorkspaceSocket";

const FEED_EVENTS = new Set(["PAGE_SHARED", "DOCUMENT_SHARED", "HIGHLIGHT_SHARED", "NEW_CONTEXT", "SUMMARY_READY"]);

export function Feed() {
  const [feedItems, setFeedItems] = useState<SharedContext[]>([]);
  const [loading, setLoading] = useState(true);
  const [shareText, setShareText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [queuedCount, setQueuedCount] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [collections, setCollections] = useState<SavedCollection[]>([]);
  const [collectionName, setCollectionName] = useState("");

  useEffect(() => {
    // Only the author may change who can see an item, so the row has to know who that is.
    readStoredSession().then((session) => setCurrentUserId(session?.userId ?? null));
  }, []);

  const savedIds = new Set(collections.flatMap((collection) => collection.items.map((item) => item.context_id)));

  const toggleSaved = async (item: SharedContext) => {
    try {
      if (savedIds.has(item.context_id)) {
        await unsaveItem(item.context_id);
      } else {
        // The name typed at the top of the Saved section, or nothing, which means Unsorted.
        await saveItem(item.context_id, collectionName.trim() || undefined);
      }
      setCollections(await listSaved());
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not change your saved items.");
    }
  };

  const toggleVisibility = async (item: SharedContext) => {
    const next = item.visibility === "private" ? "workspace" : "private";
    try {
      await setContextVisibility(item.context_id, next);
      await fetchFeed();
      setNotice(
        next === "private"
          ? "Only you and workspace admins can see that item now."
          : "That item is visible to the whole workspace again."
      );
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not change who can see that item.");
    }
  };

  const fetchFeed = useCallback(async () => {
    try {
      const data = await getContextFeed();
      setFeedItems(data);
      setCollections(await listSaved());
    } catch (error) {
      console.error("Error fetching feed:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  const flush = useCallback(async () => {
    const remaining = await flushShareQueue();
    setQueuedCount(remaining);
    if (remaining === 0) fetchFeed();
  }, [fetchFeed]);

  useEffect(() => {
    flush();
    const onOnline = () => flush();
    window.addEventListener("online", onOnline);
    return () => window.removeEventListener("online", onOnline);
  }, [flush]);

  useEffect(() => {
    fetchFeed();
    // Safety-net poll in case the WebSocket drops (FR-67 auto-reconnect).
    const interval = setInterval(fetchFeed, 20000);
    return () => clearInterval(interval);
  }, [fetchFeed]);

  useWorkspaceSocket(
    (message) => {
      if (FEED_EVENTS.has(message.event)) {
        fetchFeed();
      }
    },
    // After a reconnect, replay anything queued while the backend was unreachable.
    () => {
      flush();
    }
  );

  const handleShare = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shareText.trim()) return;

    setSubmitting(true);
    // Detect if input is a URL
    let type: "page" | "highlight" = "highlight";
    let title = "Shared Note";
    let url = "";

    if (shareText.startsWith("http://") || shareText.startsWith("https://")) {
      type = "page";
      url = shareText;
      try {
        title = new URL(shareText).hostname;
      } catch {
        title = "Shared Link";
      }
    }

    try {
      const outcome = await shareOrQueue({
        type,
        title,
        url: url || undefined,
        text_content: shareText
      });
      if (outcome.delivered) {
        setNotice(null);
        setShareText("");
        fetchFeed();
      } else if (outcome.queued) {
        setNotice("Saved locally. It will send when the backend is reachable again.");
        setShareText("");
        setQueuedCount(await shareQueue.size());
      } else {
        setNotice(outcome.error ?? "The backend refused this share.");
      }
    } catch (error) {
      console.error("Error sharing to feed:", error);
      setNotice("Could not share this item.");
    } finally {
      setSubmitting(false);
    }
  };

  const formatRelativeTime = (dateStr: string) => {
    try {
      const past = new Date(dateStr);
      const now = new Date();
      const diffMs = now.getTime() - past.getTime();
      const diffMins = Math.floor(diffMs / 60000);

      if (diffMins < 1) return "just now";
      if (diffMins < 60) return `${diffMins}m ago`;

      const diffHours = Math.floor(diffMins / 60);
      if (diffHours < 24) return `${diffHours}h ago`;

      return past.toLocaleDateString();
    } catch {
      return "some time ago";
    }
  };

  if (loading && feedItems.length === 0) {
    return <div style={{ color: "#94a3b8", textAlign: "center", padding: "16px" }}>Loading feed...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
      {/* A member's own saved items, grouped by the collection name typed here. */}
      <div style={{ backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: "8px", padding: "10px" }}>
        <div style={{ fontSize: "12px", fontWeight: 600, color: "#f1f5f9", marginBottom: "6px" }}>
          Saved
          <span style={{ marginLeft: "6px", fontWeight: 400, color: "#64748b" }}>
            {collections.reduce((total, collection) => total + collection.count, 0)} items
          </span>
        </div>
        <input
          type="text"
          value={collectionName}
          onChange={(event) => setCollectionName(event.target.value)}
          placeholder="Collection name (optional)"
          aria-label="Collection name for items you save next"
          style={{
            width: "100%",
            boxSizing: "border-box",
            backgroundColor: "#0f172a",
            color: "white",
            border: "1px solid #334155",
            borderRadius: "6px",
            padding: "6px 8px",
            fontSize: "11px"
          }}
        />
        {collections.length === 0 ? (
          <div style={{ fontSize: "11px", color: "#64748b", marginTop: "6px" }}>
            Nothing saved yet. Use the star on any item below.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "6px", marginTop: "8px" }}>
            {collections.map((collection) => (
              <div key={collection.label}>
                <div style={{ fontSize: "11px", color: "#38bdf8", fontWeight: 600 }}>
                  {collection.label} ({collection.count})
                </div>
                {collection.items.map((item) => (
                  <div
                    key={item.saved_id}
                    style={{ display: "flex", justifyContent: "space-between", gap: "8px", fontSize: "11px", color: "#cbd5e1" }}>
                    <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{item.title}</span>
                    <button
                      type="button"
                      onClick={() => toggleSaved(item)}
                      style={{ background: "none", border: "none", color: "#64748b", fontSize: "10px", cursor: "pointer", padding: 0 }}>
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Share Box Form */}
      <form onSubmit={handleShare} style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
        <textarea
          value={shareText}
          onChange={(e) => setShareText(e.target.value)}
          placeholder="Paste URL or type a text note to share with team..."
          style={{
            width: "100%",
            height: "64px",
            backgroundColor: "#1e293b",
            color: "white",
            border: "1px solid #334155",
            borderRadius: "6px",
            padding: "8px",
            fontSize: "13px",
            fontFamily: "inherit",
            resize: "none",
            boxSizing: "border-box"
          }}
        />
        <button
          type="submit"
          disabled={submitting || !shareText.trim()}
          style={{
            alignSelf: "flex-end",
            backgroundColor: submitting || !shareText.trim() ? "#475569" : "#3b82f6",
            color: "white",
            border: "none",
            borderRadius: "4px",
            padding: "6px 16px",
            fontSize: "12px",
            fontWeight: 600,
            cursor: shareText.trim() ? "pointer" : "default",
            transition: "background-color 0.2s"
          }}>
          {submitting ? "Sharing..." : "Share to Feed"}
        </button>
      </form>

      {notice && (
        <div
          role="status"
          style={{
            fontSize: "12px",
            color: "#fde68a",
            backgroundColor: "rgba(251, 191, 36, 0.12)",
            border: "1px solid rgba(251, 191, 36, 0.35)",
            borderRadius: "6px",
            padding: "6px 8px"
          }}>
          {notice}
        </div>
      )}

      {queuedCount > 0 && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "12px", color: "#94a3b8" }}>
          <span>
            {queuedCount} share{queuedCount === 1 ? "" : "s"} waiting to send
          </span>
          <button
            type="button"
            onClick={() => flush()}
            style={{ background: "none", border: "none", color: "#38bdf8", cursor: "pointer", fontSize: "12px" }}>
            Retry now
          </button>
        </div>
      )}

      {/* Feed list */}
      <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
        {feedItems.map((item) => {
          const typeIcons: Record<string, string> = {
            page: "🌐",
            highlight: "📝",
            document: "📄"
          };
          const currentIcon = typeIcons[item.type] || "📌";
          const screenshot = item.metadata?.screenshot as string | undefined;

          return (
            <div
              key={item.context_id}
              style={{
                backgroundColor: "#1e293b",
                padding: "12px",
                borderRadius: "8px",
                border: "1px solid #334155",
                display: "flex",
                flexDirection: "column",
                gap: "8px"
              }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
                <span style={{ fontSize: "14px", fontWeight: 600, color: "#f1f5f9", display: "flex", alignItems: "center", gap: "6px" }}>
                  <span>{currentIcon}</span>
                  {item.url ? (
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{ color: "#38bdf8", textDecoration: "none" }}>
                      {item.title}
                    </a>
                  ) : (
                    <span>{item.title}</span>
                  )}
                </span>
                <span style={{ fontSize: "10px", color: "#64748b", whiteSpace: "nowrap" }}>
                  {formatRelativeTime(item.created_at)}
                </span>
              </div>

              {screenshot && (
                <img
                  src={screenshot}
                  alt={`Screenshot of ${item.title}`}
                  style={{ width: "100%", borderRadius: "6px", border: "1px solid #334155" }}
                />
              )}

              {/* AI generated summary */}
              {item.summary && (
                <div style={{ fontSize: "12px", color: "#94a3b8", lineHeight: "1.4", paddingLeft: "4px", borderLeft: "2px solid #3b82f6" }}>
                  {item.summary}
                </div>
              )}

              {/* Who shared it, and who else can see it. The author can change that here. */}
              <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: "6px" }}>
                {item.visibility === "private" ? (
                  <span
                    title="Only you and workspace admins can see this"
                    style={{ fontSize: "10px", color: "#fbbf24", border: "1px solid rgba(251,191,36,0.4)", padding: "2px 6px", borderRadius: "10px" }}>
                    Private
                  </span>
                ) : null}
                <button
                  type="button"
                  onClick={() => toggleSaved(item)}
                  aria-pressed={savedIds.has(item.context_id)}
                  style={{
                    background: "none",
                    border: "none",
                    color: savedIds.has(item.context_id) ? "#fbbf24" : "#64748b",
                    fontSize: "10px",
                    cursor: "pointer",
                    padding: 0
                  }}>
                  {savedIds.has(item.context_id) ? "★ Saved" : "☆ Save"}
                </button>
                {item.created_by === currentUserId ? (
                  <button
                    type="button"
                    onClick={() => toggleVisibility(item)}
                    style={{
                      background: "none",
                      border: "none",
                      color: "#38bdf8",
                      fontSize: "10px",
                      cursor: "pointer",
                      padding: 0
                    }}>
                    {item.visibility === "private" ? "Share with workspace" : "Make private"}
                  </button>
                ) : null}
                <span style={{ fontSize: "10px", color: "#cbd5e1", backgroundColor: "#334155", padding: "2px 6px", borderRadius: "10px" }}>
                  👤 {item.created_by}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
