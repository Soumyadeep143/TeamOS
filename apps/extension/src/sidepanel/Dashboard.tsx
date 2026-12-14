import React, { useCallback, useEffect, useState } from "react";
import { getContextFeed, getProgress, getWorkspace, listMembers, listNotifications, markNotificationRead } from "@teamos/sdk";
import type { Notification, ProgressSummary, SharedContext, Workspace } from "@teamos/types";
import { duplicateExplanation, notificationTitle } from "../duplicates";
import { ONBOARDING_KEY, ONBOARDING_STEPS, shouldShowOnboarding } from "../onboarding";
import { DEMO_WORKSPACE_ID, useWorkspaceSocket } from "../hooks/useWorkspaceSocket";

const REFRESH_EVENTS = new Set([
  "PROGRESS_UPDATED", "TASK_CREATED", "TASK_UPDATED", "TASK_COMPLETED",
  "USER_ACTIVE", "USER_IDLE", "USER_BUSY", "USER_LEFT",
  "PAGE_SHARED", "DOCUMENT_SHARED", "HIGHLIGHT_SHARED", "NEW_CONTEXT", "DUPLICATE_FOUND",
]);

export function Dashboard() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [progress, setProgress] = useState<ProgressSummary | null>(null);
  const [onlineCount, setOnlineCount] = useState(0);
  const [recentDiscoveries, setRecentDiscoveries] = useState<SharedContext[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [loading, setLoading] = useState(true);

  const fetchOverview = useCallback(async () => {
    try {
      const [ws, progressSummary, members, feed] = await Promise.all([
        getWorkspace(DEMO_WORKSPACE_ID),
        getProgress(),
        listMembers(),
        getContextFeed(),
      ]);
      setWorkspace(ws);
      setProgress(progressSummary);
      setOnlineCount(members.filter((m) => m.status === "online" || m.status === "busy").length);
      setRecentDiscoveries(feed.slice(0, 3));
      const found = await listNotifications();
      // Unread first, newest first within each group: what needs attention is on top.
      setNotifications(
        [...found]
          .sort((a, b) => Number(a.read) - Number(b.read) || String(b.created_at).localeCompare(String(a.created_at)))
          .slice(0, 5)
      );
    } catch (error) {
      console.error("Error fetching workspace overview:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverview();
    const interval = setInterval(fetchOverview, 20000);
    return () => clearInterval(interval);
  }, [fetchOverview]);

  useEffect(() => {
    chrome.storage.local.get(ONBOARDING_KEY).then((stored) => setShowOnboarding(shouldShowOnboarding(stored)));
  }, []);

  const dismissOnboarding = async () => {
    setShowOnboarding(false);
    await chrome.storage.local.set({ [ONBOARDING_KEY]: true });
  };

  const dismiss = async (notificationId: string) => {
    try {
      await markNotificationRead(notificationId);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === notificationId ? { ...n, read: true } : n))
      );
    } catch (error) {
      console.error("Error marking notification read:", error);
    }
  };

  useWorkspaceSocket((message) => {
    if (REFRESH_EVENTS.has(message.event)) {
      fetchOverview();
    }
  });

  if (loading && !workspace) {
    return <div style={{ color: "#94a3b8", textAlign: "center", padding: "16px" }}>Loading workspace overview...</div>;
  }

  const statTile = (label: string, value: string | number, accent: string) => (
    <div style={{ backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: "8px", padding: "12px", flex: 1 }}>
      <div style={{ fontSize: "20px", fontWeight: 700, color: accent }}>{value}</div>
      <div style={{ fontSize: "11px", color: "#94a3b8", marginTop: "2px" }}>{label}</div>
    </div>
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
      {showOnboarding ? (
        <div
          style={{
            backgroundColor: "#0f172a",
            border: "1px solid #38bdf8",
            borderRadius: "8px",
            padding: "12px",
            display: "flex",
            flexDirection: "column",
            gap: "8px"
          }}>
          <div style={{ fontSize: "13px", fontWeight: 700, color: "#f8fafc" }}>Welcome to TeamOS</div>
          <ol style={{ margin: 0, paddingLeft: "18px", display: "flex", flexDirection: "column", gap: "6px" }}>
            {ONBOARDING_STEPS.map((step) => (
              <li key={step.title} style={{ fontSize: "12px", color: "#cbd5e1", lineHeight: 1.45 }}>
                <span style={{ fontWeight: 600, color: "#e2e8f0" }}>{step.title}.</span> {step.detail}
              </li>
            ))}
          </ol>
          <button
            type="button"
            onClick={dismissOnboarding}
            style={{
              alignSelf: "flex-start",
              backgroundColor: "#3b82f6",
              color: "white",
              border: "none",
              borderRadius: "6px",
              padding: "6px 12px",
              fontSize: "12px",
              fontWeight: 600,
              cursor: "pointer"
            }}>
            Got it
          </button>
        </div>
      ) : null}
      <div>
        <div style={{ fontSize: "16px", fontWeight: 700, color: "#f8fafc" }}>{workspace?.name ?? "Workspace"}</div>
        <div style={{ fontSize: "12px", color: "#94a3b8" }}>{workspace?.description}</div>
      </div>

      <div style={{ display: "flex", gap: "8px" }}>
        {statTile("Members Online", onlineCount, "#10b981")}
        {statTile("Sprint Progress", `${progress?.sprint_progress ?? 0}%`, "#3b82f6")}
      </div>
      <div style={{ display: "flex", gap: "8px" }}>
        {statTile("Total Tasks", progress?.total_tasks ?? 0, "#f59e0b")}
        {statTile("Completed", progress?.completed_tasks ?? 0, "#a855f7")}
      </div>

      <div>
        <div style={{ fontSize: "13px", fontWeight: 600, color: "#f1f5f9", marginBottom: "8px" }}>Recent Discoveries</div>
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          {recentDiscoveries.length === 0 && (
            <div style={{ fontSize: "12px", color: "#64748b" }}>No shared knowledge yet. Share your first webpage.</div>
          )}
          {recentDiscoveries.map((item) => (
            <div
              key={item.context_id}
              style={{ backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: "6px", padding: "8px 10px", fontSize: "12px", color: "#e2e8f0" }}>
              {item.title}
            </div>
          ))}
        </div>
      </div>

      {/* Notifications: unread first. A duplicate is explained rather than announced. */}
      <div>
        <div style={{ fontSize: "13px", fontWeight: 600, color: "#f1f5f9", marginBottom: "8px" }}>
          Notifications
          {notifications.filter((n) => !n.read).length > 0 ? (
            <span style={{ marginLeft: "8px", fontSize: "11px", color: "#38bdf8" }}>
              {notifications.filter((n) => !n.read).length} unread
            </span>
          ) : null}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          {notifications.length === 0 && (
            <div style={{ fontSize: "12px", color: "#64748b" }}>Nothing new.</div>
          )}
          {notifications.map((notification) => {
            const explanation = duplicateExplanation(notification);
            return (
              <div
                key={notification.notification_id}
                style={{
                  backgroundColor: "#1e293b",
                  border: notification.read ? "1px solid #334155" : "1px solid #38bdf8",
                  borderRadius: "6px",
                  padding: "8px 10px"
                }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", alignItems: "baseline" }}>
                  <span style={{ fontSize: "12px", fontWeight: 600, color: "#f1f5f9" }}>
                    {notificationTitle(notification)}
                  </span>
                  {!notification.read ? (
                    <button
                      type="button"
                      onClick={() => dismiss(notification.notification_id)}
                      style={{
                        background: "none",
                        border: "none",
                        color: "#38bdf8",
                        fontSize: "11px",
                        cursor: "pointer",
                        padding: 0
                      }}>
                      Mark read
                    </button>
                  ) : null}
                </div>
                <div style={{ fontSize: "12px", color: "#e2e8f0", lineHeight: 1.45, marginTop: "2px" }}>
                  {explanation ? explanation.summary : notification.message}
                </div>
                {explanation ? (
                  <div style={{ fontSize: "11px", color: "#94a3b8", lineHeight: 1.4, marginTop: "4px" }}>
                    {explanation.caveat}
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
