import React, { useCallback, useEffect, useState } from "react";
import {
  createApiKey,
  createWebhook,
  deleteWebhook,
  getIdentity,
  getWorkspace,
  listApiKeys,
  listMembers,
  listWebhookDeliveries,
  listWebhooks,
  revokeApiKey,
  rotateWebhookSecret,
  setWebhookActive,
  updateMemberPresence,
  updateWorkspace
} from "@teamos/sdk";
import { canCreateKey, describeLastUsed, isStale, revokeWarning, scopeSummary, SCOPE_CONSEQUENCES } from "../apiKeys";
import {
  canSubmitDestination,
  describeDelivery,
  describeDestinationState,
  describeUrl,
  eventLabel,
  kindLabel,
  slackUrlProblem,
  WEBHOOK_EVENTS
} from "../integrations";
import type { ApiKeySummary } from "@teamos/types";
import type { WebhookDeliverySummary, WebhookEndpointSummary, WebhookKind } from "@teamos/types";
import type { Member } from "@teamos/types";
import { useWorkspaceSocket } from "../hooks/useWorkspaceSocket";

const PRESENCE_EVENTS = new Set(["USER_ACTIVE", "USER_IDLE", "USER_BUSY", "USER_LEFT"]);

export function Team() {
  const [members, setMembers] = useState<Member[]>([]);
  const [loading, setLoading] = useState(true);
  const [focusMode, setFocusMode] = useState(false);
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [workspaceName, setWorkspaceName] = useState("");
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [settingsSaved, setSettingsSaved] = useState(false);
  const [apiKeys, setApiKeys] = useState<ApiKeySummary[]>([]);
  const [keyName, setKeyName] = useState("");
  const [keyScopes, setKeyScopes] = useState<string[]>([]);
  const [newKeySecret, setNewKeySecret] = useState<string | null>(null);
  const [confirmingRevoke, setConfirmingRevoke] = useState<string | null>(null);
  const [keyError, setKeyError] = useState<string | null>(null);
  const [destinations, setDestinations] = useState<WebhookEndpointSummary[]>([]);
  const [deliveries, setDeliveries] = useState<WebhookDeliverySummary[]>([]);
  const [destinationKind, setDestinationKind] = useState<WebhookKind>("slack");
  const [destinationUrl, setDestinationUrl] = useState("");
  const [destinationEvents, setDestinationEvents] = useState<string[]>([]);
  const [destinationError, setDestinationError] = useState<string | null>(null);
  // The same box shows a secret after creating a destination and after rotating one, but the two
  // situations are not the same: on creation nothing stopped working, and saying it did is a lie the
  // person will act on.
  const [newSigningSecret, setNewSigningSecret] = useState<{
    endpointId: string;
    secret: string;
    reason: "created" | "rotated";
  } | null>(null);
  const [confirmingDelete, setConfirmingDelete] = useState<string | null>(null);

  const fetchMembers = useCallback(async () => {
    try {
      const data = await listMembers();
      setMembers(data);
      // The signed-in account, not a fixed id: with real accounts a hardcoded id shows
      // somebody else's presence as if it were yours.
      const identity = await getIdentity();
      setCurrentUserId(identity.user_id);
      setRole(identity.role);
      setWorkspaceId(identity.workspace_id);
      const workspace = await getWorkspace(identity.workspace_id);
      setWorkspaceName((previous) => previous || workspace.name);
      if (identity.role === "owner" || identity.role === "admin") {
        setApiKeys(await listApiKeys(identity.workspace_id));
        setDestinations(await listWebhooks(identity.workspace_id));
        setDeliveries(await listWebhookDeliveries(identity.workspace_id, 10));
      }
      const currentUser = data.find((m) => m.user_id === identity.user_id);
      if (currentUser) {
        setFocusMode(currentUser.status === "busy");
      }
    } catch (error) {
      console.error("Error fetching members:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchMembers();
    // Safety-net poll in case the WebSocket drops (FR-67 auto-reconnect).
    const interval = setInterval(fetchMembers, 15000);
    return () => clearInterval(interval);
  }, [fetchMembers]);

  useWorkspaceSocket((message) => {
    if (PRESENCE_EVENTS.has(message.event)) {
      fetchMembers();
    }
  });

  const toggleFocusMode = async () => {
    const newStatus = focusMode ? "online" : "busy";
    setFocusMode(!focusMode);
    try {
      if (!currentUserId) return;
      await updateMemberPresence(currentUserId, {
        status: newStatus,
        current_activity: newStatus === "busy" ? "Focus Mode enabled" : "Working in browser"
      });
      fetchMembers();
    } catch (error) {
      console.error("Error toggling focus mode:", error);
    }
  };

  // Helper to calculate team overlap free hours (Monday schedule is the demo slot)
  const calculateOverlap = () => {
    // Collect all monday schedules
    const schedules: { start: number; end: number }[] = [];
    members.forEach((m) => {
      const mon = m.availability.find((a) => a.day === "Monday");
      if (mon) {
        const [sHour, sMin] = mon.start_time.split(":").map(Number);
        const [eHour, eMin] = mon.end_time.split(":").map(Number);
        schedules.push({
          start: sHour + sMin / 60,
          end: eHour + eMin / 60
        });
      }
    });

    if (schedules.length === 0) return "No shared availability scheduled";

    // Find the intersection
    let maxStart = Math.max(...schedules.map((s) => s.start));
    let minEnd = Math.min(...schedules.map((s) => s.end));

    if (maxStart < minEnd) {
      const formatTime = (time: number) => {
        const hours = Math.floor(time);
        const mins = Math.round((time - hours) * 60);
        return `${hours.toString().padStart(2, "0")}:${mins.toString().padStart(2, "0")}`;
      };
      return `Monday Overlap: ${formatTime(maxStart)} - ${formatTime(minEnd)}`;
    }
    return "No overlapping schedule slots found";
  };

  if (loading && members.length === 0) {
    return <div style={{ color: "#94a3b8", textAlign: "center", padding: "16px" }}>Loading team presence...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
      {/* Self presence / focus mode switch */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          backgroundColor: "#1e293b",
          padding: "12px",
          borderRadius: "8px",
          border: "1px solid #334155"
        }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: "14px" }}>Focus Mode</div>
          <div style={{ fontSize: "12px", color: "#94a3b8" }}>DND - Suppress team alerts</div>
        </div>
        <button
          onClick={toggleFocusMode}
          style={{
            backgroundColor: focusMode ? "#ef4444" : "#10b981",
            color: "white",
            border: "none",
            borderRadius: "16px",
            padding: "6px 14px",
            fontSize: "12px",
            fontWeight: 600,
            cursor: "pointer",
            transition: "all 0.2s"
          }}>
          {focusMode ? "ON" : "OFF"}
        </button>
      </div>

      {/* Member cards */}
      <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
        {members.map((member) => {
          const isUserSelf = member.user_id === currentUserId;
          const statusColors: Record<string, string> = {
            online: "#10b981",
            busy: "#ef4444",
            idle: "#f59e0b",
            offline: "#64748b"
          };
          const currentDotColor = statusColors[member.status] || "#64748b";

          return (
            <div
              key={member.user_id}
              style={{
                backgroundColor: "#1e293b",
                padding: "12px",
                borderRadius: "8px",
                border: "1px solid #334155",
                display: "flex",
                flexDirection: "column",
                gap: "8px"
              }}>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                {/* Initials badge */}
                <div
                  style={{
                    width: "36px",
                    height: "36px",
                    borderRadius: "50%",
                    backgroundColor: "#3b82f6",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontWeight: 700,
                    fontSize: "14px",
                    color: "white",
                    position: "relative"
                  }}>
                  {member.display_name.slice(0, 2).toUpperCase()}
                  <div
                    style={{
                      width: "10px",
                      height: "10px",
                      borderRadius: "50%",
                      backgroundColor: currentDotColor,
                      position: "absolute",
                      bottom: 0,
                      right: 0,
                      border: "2px solid #1e293b"
                    }}
                  />
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: "14px", fontWeight: 600, display: "flex", alignItems: "center", gap: "6px" }}>
                    {member.display_name}
                    {isUserSelf && <span style={{ fontSize: "10px", color: "#3b82f6", backgroundColor: "#1e3a8a", padding: "1px 6px", borderRadius: "10px" }}>You</span>}
                  </div>
                  <div style={{ fontSize: "11px", color: "#94a3b8" }}>
                    Status: <span style={{ color: currentDotColor }}>{member.status}</span>
                  </div>
                </div>
                <div style={{ fontSize: "13px", fontWeight: 700, color: "#3b82f6" }}>{member.progress}%</div>
              </div>

              {/* Progress bar */}
              <div style={{ width: "100%", height: "6px", backgroundColor: "#334155", borderRadius: "3px", overflow: "hidden" }}>
                <div style={{ width: `${member.progress}%`, height: "100%", backgroundColor: "#3b82f6", borderRadius: "3px" }} />
              </div>

              {/* Activity / website details */}
              {member.current_activity && (
                <div style={{ fontSize: "12px", color: "#e2e8f0", backgroundColor: "#0f172a", padding: "6px 8px", borderRadius: "4px" }}>
                  🔍 {member.current_activity}
                </div>
              )}

              {/* Individual availability slots */}
              {member.availability.length > 0 && (
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "2px" }}>
                  {member.availability.map((av, idx) => (
                    <span key={idx} style={{ fontSize: "10px", backgroundColor: "#334155", color: "#cbd5e1", padding: "2px 6px", borderRadius: "4px" }}>
                      📅 {av.day}: {av.start_time}-{av.end_time}
                    </span>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Action Plan overlap indicator */}
      <div
        style={{
          marginTop: "8px",
          backgroundColor: "#1e3a8a",
          border: "1px solid #2563eb",
          padding: "12px",
          borderRadius: "8px",
          color: "#bfdbfe"
        }}>
        <div style={{ fontWeight: 600, fontSize: "13px", display: "flex", alignItems: "center", gap: "6px", marginBottom: "4px" }}>
          🚀 Team Overlap Coordinate
        </div>
        <div style={{ fontSize: "12px", fontWeight: 500 }}>{calculateOverlap()}</div>
        <div style={{ fontSize: "11px", color: "#93c5fd", marginTop: "4px" }}>
          Shared schedule mapping helps plan synchronous action sprints.
        </div>

      {role === "owner" || role === "admin" ? (
        <div style={{ backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: "8px", padding: "12px" }}>
          <div style={{ fontSize: "13px", fontWeight: 600, color: "#f1f5f9", marginBottom: "8px" }}>
            Workspace settings
          </div>
          <label htmlFor="workspace-name" style={{ fontSize: "11px", color: "#94a3b8" }}>
            Name
          </label>
          <input
            id="workspace-name"
            type="text"
            value={workspaceName}
            onChange={(event) => {
              setWorkspaceName(event.target.value);
              setSettingsSaved(false);
            }}
            style={{
              width: "100%",
              boxSizing: "border-box",
              marginTop: "4px",
              backgroundColor: "#0f172a",
              color: "white",
              border: "1px solid #334155",
              borderRadius: "6px",
              padding: "8px 10px",
              fontSize: "12px"
            }}
          />
          <button
            type="button"
            onClick={async () => {
              if (!workspaceId) return;
              try {
                await updateWorkspace(workspaceId, { name: workspaceName.trim() });
                setSettingsError(null);
                setSettingsSaved(true);
              } catch (error) {
                setSettingsSaved(false);
                setSettingsError(error instanceof Error ? error.message : "Could not save the workspace name.");
              }
            }}
            style={{
              marginTop: "8px",
              backgroundColor: "#3b82f6",
              color: "white",
              border: "none",
              borderRadius: "6px",
              padding: "6px 12px",
              fontSize: "12px",
              fontWeight: 600,
              cursor: "pointer"
            }}>
            Save
          </button>
          {settingsSaved ? (
            <span role="status" style={{ marginLeft: "8px", fontSize: "11px", color: "#10b981" }}>
              Saved
            </span>
          ) : null}
          {settingsError ? (
            <p role="alert" style={{ fontSize: "11px", color: "#fca5a5", margin: "6px 0 0" }}>
              {settingsError}
            </p>
          ) : null}
        </div>
      ) : null}

      {role === "owner" || role === "admin" ? (
        <div style={{ backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: "8px", padding: "12px" }}>
          <div style={{ fontSize: "13px", fontWeight: 600, color: "#f1f5f9", marginBottom: "4px" }}>API keys</div>
          <div style={{ fontSize: "11px", color: "#94a3b8", lineHeight: 1.4, marginBottom: "8px" }}>
            A key belongs to this workspace, not to a person. The secret is shown once, so copy it before you close
            this panel: it cannot be read back.
          </div>

          {apiKeys.length === 0 ? (
            <div style={{ fontSize: "11px", color: "#64748b", marginBottom: "8px" }}>No keys yet.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px", marginBottom: "10px" }}>
              {apiKeys.map((key) => (
                <div key={key.key_id} style={{ border: "1px solid #334155", borderRadius: "6px", padding: "8px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", alignItems: "baseline" }}>
                    <span style={{ fontSize: "12px", fontWeight: 600, color: "#f1f5f9" }}>{key.name}</span>
                    <span style={{ fontSize: "10px", color: "#64748b" }}>tk_{key.prefix}…</span>
                  </div>
                  <div style={{ fontSize: "11px", color: "#94a3b8", marginTop: "2px" }}>{scopeSummary(key.scopes)}</div>
                  <div style={{ fontSize: "11px", color: isStale(key) ? "#fbbf24" : "#64748b", marginTop: "2px" }}>
                    {describeLastUsed(key.last_used_at)}
                    {isStale(key) ? " - worth revoking if nothing uses it" : ""}
                  </div>
                  {confirmingRevoke === key.key_id ? (
                    <div style={{ marginTop: "6px" }}>
                      <div style={{ fontSize: "11px", color: "#fca5a5", lineHeight: 1.4 }}>{revokeWarning(key)}</div>
                      <div style={{ display: "flex", gap: "8px", marginTop: "6px", alignItems: "center" }}>
                        <button
                          type="button"
                          onClick={async () => {
                            if (!workspaceId) return;
                            try {
                              await revokeApiKey(workspaceId, key.key_id);
                              setApiKeys(await listApiKeys(workspaceId));
                              setConfirmingRevoke(null);
                            } catch (error) {
                              setKeyError(error instanceof Error ? error.message : "Could not revoke that key.");
                            }
                          }}
                          style={{
                            backgroundColor: "#b91c1c",
                            color: "white",
                            border: "none",
                            borderRadius: "6px",
                            padding: "4px 10px",
                            fontSize: "11px",
                            fontWeight: 600,
                            cursor: "pointer"
                          }}>
                          Revoke {key.name}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmingRevoke(null)}
                          style={{ background: "none", border: "none", color: "#94a3b8", fontSize: "11px", cursor: "pointer" }}>
                          Keep it
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmingRevoke(key.key_id)}
                      style={{ background: "none", border: "none", color: "#38bdf8", fontSize: "11px", cursor: "pointer", padding: 0, marginTop: "4px" }}>
                      Revoke
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}

          <label htmlFor="api-key-name" style={{ fontSize: "11px", color: "#94a3b8" }}>
            New key name
          </label>
          <input
            id="api-key-name"
            type="text"
            value={keyName}
            onChange={(event) => setKeyName(event.target.value)}
            placeholder="e.g. Q1 dashboard"
            style={{
              width: "100%",
              boxSizing: "border-box",
              marginTop: "4px",
              backgroundColor: "#0f172a",
              color: "white",
              border: "1px solid #334155",
              borderRadius: "6px",
              padding: "8px 10px",
              fontSize: "12px"
            }}
          />
          <div style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "4px" }}>
            {(["read", "write"] as const).map((scope) => (
              <label key={scope} style={{ display: "flex", gap: "8px", alignItems: "flex-start", fontSize: "11px", color: "#cbd5e1" }}>
                <input
                  type="checkbox"
                  checked={keyScopes.includes(scope)}
                  onChange={(event) =>
                    setKeyScopes((previous) =>
                      event.target.checked ? [...previous, scope] : previous.filter((s) => s !== scope)
                    )
                  }
                  style={{ marginTop: "2px" }}
                />
                <span>
                  <strong style={{ color: "#e2e8f0" }}>{scope}</strong> - {SCOPE_CONSEQUENCES[scope]}
                </span>
              </label>
            ))}
          </div>
          <button
            type="button"
            disabled={!canCreateKey(keyName, keyScopes) || !workspaceId}
            onClick={async () => {
              if (!workspaceId) return;
              try {
                const created = await createApiKey(workspaceId, keyName.trim(), keyScopes);
                setNewKeySecret(created.key);
                setKeyName("");
                setKeyScopes([]);
                setKeyError(null);
                setApiKeys(await listApiKeys(workspaceId));
              } catch (error) {
                setKeyError(error instanceof Error ? error.message : "Could not create that key.");
              }
            }}
            style={{
              marginTop: "8px",
              backgroundColor: canCreateKey(keyName, keyScopes) ? "#3b82f6" : "#475569",
              color: "white",
              border: "none",
              borderRadius: "6px",
              padding: "6px 12px",
              fontSize: "12px",
              fontWeight: 600,
              cursor: canCreateKey(keyName, keyScopes) ? "pointer" : "not-allowed"
            }}>
            Create key
          </button>

          {newKeySecret ? (
            <div style={{ marginTop: "10px", border: "1px solid #38bdf8", borderRadius: "6px", padding: "8px" }}>
              <div style={{ fontSize: "11px", color: "#f1f5f9", fontWeight: 600 }}>
                Copy this now - it is shown once and cannot be read back
              </div>
              <code
                style={{
                  display: "block",
                  marginTop: "4px",
                  fontSize: "11px",
                  color: "#e2e8f0",
                  wordBreak: "break-all",
                  backgroundColor: "#0f172a",
                  padding: "6px",
                  borderRadius: "4px"
                }}>
                {newKeySecret}
              </code>
              <button
                type="button"
                onClick={() => setNewKeySecret(null)}
                style={{ background: "none", border: "none", color: "#38bdf8", fontSize: "11px", cursor: "pointer", padding: 0, marginTop: "6px" }}>
                I have copied it
              </button>
            </div>
          ) : null}

          {keyError ? (
            <p role="alert" style={{ fontSize: "11px", color: "#fca5a5", margin: "6px 0 0" }}>
              {keyError}
            </p>
          ) : null}
        </div>
      ) : null}

      {role === "owner" || role === "admin" ? (
        <div style={{ backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: "8px", padding: "12px" }}>
          <div style={{ fontSize: "13px", fontWeight: 600, color: "#f1f5f9", marginBottom: "4px" }}>Integrations</div>
          <div style={{ fontSize: "11px", color: "#94a3b8", lineHeight: 1.4, marginBottom: "8px" }}>
            Where workspace events are sent. A Slack channel posts one line per event; a signed webhook posts JSON with
            a signature your receiver can check.
          </div>

          {destinations.length === 0 ? (
            <div style={{ fontSize: "11px", color: "#64748b", marginBottom: "8px" }}>Nothing is connected yet.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px", marginBottom: "10px" }}>
              {destinations.map((destination) => {
                const recent = deliveries.filter((delivery) => delivery.endpoint_id === destination.endpoint_id).slice(0, 3);
                return (
                  <div key={destination.endpoint_id} style={{ border: "1px solid #334155", borderRadius: "6px", padding: "8px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", alignItems: "baseline" }}>
                      <span style={{ fontSize: "12px", fontWeight: 600, color: "#f1f5f9" }}>{kindLabel(destination.kind)}</span>
                      <span style={{ fontSize: "10px", color: "#64748b" }}>{describeUrl(destination.url)}</span>
                    </div>
                    <div style={{ fontSize: "11px", color: destination.active ? "#10b981" : "#fbbf24", marginTop: "2px", lineHeight: 1.4 }}>
                      {describeDestinationState(destination)}
                    </div>
                    <div style={{ fontSize: "11px", color: "#94a3b8", marginTop: "2px" }}>
                      {destination.events.map(eventLabel).join("; ")}
                    </div>
                    {recent.length > 0 ? (
                      <ul style={{ margin: "6px 0 0", paddingLeft: "14px", fontSize: "10px", color: "#64748b", lineHeight: 1.5 }}>
                        {recent.map((delivery) => (
                          <li key={delivery.delivery_id}>
                            {eventLabel(delivery.event)}: {describeDelivery(delivery)}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <div style={{ fontSize: "10px", color: "#64748b", marginTop: "4px" }}>Nothing has fired yet.</div>
                    )}
                    <div style={{ display: "flex", gap: "10px", marginTop: "6px", flexWrap: "wrap", alignItems: "center" }}>
                      <button
                        type="button"
                        onClick={async () => {
                          if (!workspaceId) return;
                          try {
                            await setWebhookActive(workspaceId, destination.endpoint_id, !destination.active);
                            setDestinations(await listWebhooks(workspaceId));
                            setDestinationError(null);
                          } catch (error) {
                            setDestinationError(error instanceof Error ? error.message : "Could not change that destination.");
                          }
                        }}
                        style={{ background: "none", border: "none", color: "#38bdf8", fontSize: "11px", cursor: "pointer", padding: 0 }}>
                        {destination.active ? "Turn off" : "Turn back on"}
                      </button>
                      {destination.kind === "signed" ? (
                        <button
                          type="button"
                          onClick={async () => {
                            if (!workspaceId) return;
                            try {
                              const rotated = await rotateWebhookSecret(workspaceId, destination.endpoint_id);
                              setNewSigningSecret({
                                endpointId: destination.endpoint_id,
                                secret: rotated.secret,
                                reason: "rotated"
                              });
                              setDestinationError(null);
                            } catch (error) {
                              setDestinationError(error instanceof Error ? error.message : "Could not rotate the secret.");
                            }
                          }}
                          style={{ background: "none", border: "none", color: "#38bdf8", fontSize: "11px", cursor: "pointer", padding: 0 }}>
                          Rotate signing secret
                        </button>
                      ) : null}
                      {confirmingDelete === destination.endpoint_id ? (
                        <span style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                          <span style={{ fontSize: "10px", color: "#fca5a5" }}>Remove this destination?</span>
                          <button
                            type="button"
                            onClick={async () => {
                              if (!workspaceId) return;
                              try {
                                await deleteWebhook(workspaceId, destination.endpoint_id);
                                setDestinations(await listWebhooks(workspaceId));
                                setConfirmingDelete(null);
                              } catch (error) {
                                setDestinationError(error instanceof Error ? error.message : "Could not remove that destination.");
                              }
                            }}
                            style={{ background: "none", border: "none", color: "#fca5a5", fontSize: "11px", cursor: "pointer", padding: 0, fontWeight: 600 }}>
                            Remove
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmingDelete(null)}
                            style={{ background: "none", border: "none", color: "#94a3b8", fontSize: "11px", cursor: "pointer", padding: 0 }}>
                            Keep it
                          </button>
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmingDelete(destination.endpoint_id)}
                          style={{ background: "none", border: "none", color: "#94a3b8", fontSize: "11px", cursor: "pointer", padding: 0 }}>
                          Remove
                        </button>
                      )}
                    </div>
                    {newSigningSecret?.endpointId === destination.endpoint_id ? (
                      <div style={{ marginTop: "8px", border: "1px solid #38bdf8", borderRadius: "6px", padding: "8px" }}>
                        <div style={{ fontSize: "11px", color: "#f1f5f9", fontWeight: 600 }}>
                          {newSigningSecret.reason === "rotated"
                            ? "The old secret stopped working. Copy the new one now - it is shown once"
                            : "Copy this now - it is shown once and cannot be read back. Your receiver checks every request with it."}
                        </div>
                        <code
                          style={{
                            display: "block",
                            marginTop: "4px",
                            fontSize: "11px",
                            color: "#e2e8f0",
                            wordBreak: "break-all",
                            backgroundColor: "#0f172a",
                            padding: "6px",
                            borderRadius: "4px"
                          }}>
                          {newSigningSecret.secret}
                        </code>
                        <button
                          type="button"
                          onClick={() => setNewSigningSecret(null)}
                          style={{ background: "none", border: "none", color: "#38bdf8", fontSize: "11px", cursor: "pointer", padding: 0, marginTop: "6px" }}>
                          I have copied it
                        </button>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}

          <fieldset style={{ border: "none", padding: 0, margin: 0 }}>
            <legend style={{ fontSize: "11px", color: "#94a3b8", padding: 0 }}>Add a destination</legend>
            <div style={{ display: "flex", gap: "10px", marginTop: "4px", flexWrap: "wrap" }}>
              {(["slack", "signed"] as const).map((kind) => (
                <label key={kind} style={{ display: "flex", gap: "6px", alignItems: "center", fontSize: "11px", color: "#cbd5e1" }}>
                  <input
                    type="radio"
                    name="destination-kind"
                    checked={destinationKind === kind}
                    onChange={() => setDestinationKind(kind)}
                  />
                  {kindLabel(kind)}
                </label>
              ))}
            </div>
            <input
              aria-label="Destination URL"
              type="url"
              value={destinationUrl}
              onChange={(event) => setDestinationUrl(event.target.value)}
              placeholder={destinationKind === "slack" ? "https://hooks.slack.com/services/..." : "https://your-service.example/hooks"}
              style={{
                width: "100%",
                boxSizing: "border-box",
                marginTop: "6px",
                backgroundColor: "#0f172a",
                color: "white",
                border: "1px solid #334155",
                borderRadius: "6px",
                padding: "8px 10px",
                fontSize: "12px"
              }}
            />
            {destinationKind === "slack" && destinationUrl.trim() && slackUrlProblem(destinationUrl) ? (
              <p style={{ fontSize: "10px", color: "#fbbf24", margin: "4px 0 0", lineHeight: 1.4 }}>
                {slackUrlProblem(destinationUrl)}
              </p>
            ) : null}
            <div style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "4px" }}>
              {WEBHOOK_EVENTS.map((event) => (
                <label key={event.id} style={{ display: "flex", gap: "8px", alignItems: "flex-start", fontSize: "11px", color: "#cbd5e1" }}>
                  <input
                    type="checkbox"
                    checked={destinationEvents.includes(event.id)}
                    onChange={(changeEvent) =>
                      setDestinationEvents((previous) =>
                        changeEvent.target.checked ? [...previous, event.id] : previous.filter((id) => id !== event.id)
                      )
                    }
                    style={{ marginTop: "2px" }}
                  />
                  <span>{event.label}</span>
                </label>
              ))}
            </div>
            <button
              type="button"
              disabled={!canSubmitDestination(destinationKind, destinationUrl, destinationEvents) || !workspaceId}
              onClick={async () => {
                if (!workspaceId) return;
                try {
                  const created = await createWebhook(workspaceId, {
                    url: destinationUrl.trim(),
                    events: destinationEvents,
                    kind: destinationKind
                  });
                  if (created.secret) {
                    setNewSigningSecret({ endpointId: created.endpoint_id, secret: created.secret, reason: "created" });
                  }
                  setDestinationUrl("");
                  setDestinationEvents([]);
                  setDestinationError(null);
                  setDestinations(await listWebhooks(workspaceId));
                } catch (error) {
                  setDestinationError(error instanceof Error ? error.message : "Could not add that destination.");
                }
              }}
              style={{
                marginTop: "8px",
                backgroundColor: canSubmitDestination(destinationKind, destinationUrl, destinationEvents) ? "#3b82f6" : "#475569",
                color: "white",
                border: "none",
                borderRadius: "6px",
                padding: "6px 12px",
                fontSize: "12px",
                fontWeight: 600,
                cursor: canSubmitDestination(destinationKind, destinationUrl, destinationEvents) ? "pointer" : "not-allowed"
              }}>
              Add destination
            </button>
          </fieldset>

          {destinationError ? (
            <p role="alert" style={{ fontSize: "11px", color: "#fca5a5", margin: "6px 0 0" }}>
              {destinationError}
            </p>
          ) : null}
        </div>
      ) : null}
      </div>
    </div>
  );
}
