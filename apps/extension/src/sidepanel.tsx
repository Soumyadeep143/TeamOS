import React, { useEffect, useState } from "react";
import { ensureSession, signIn } from "./session";
import { COLD_START_HINT, coldStartStatus, retryDelayMs } from "./cold-start";
import { Team } from "./sidepanel/Team";
import { Feed } from "./sidepanel/Feed";
import { Tasks } from "./sidepanel/Tasks";
import { AI } from "./sidepanel/AI";
import { Dashboard } from "./sidepanel/Dashboard";
import { Knowledge } from "./sidepanel/Knowledge";
import { Search } from "./sidepanel/Search";
import { Timeline } from "./sidepanel/Timeline";

type Tab = "dashboard" | "presence" | "feed" | "tasks" | "ai" | "knowledge" | "search" | "timeline";

const TABS: { id: Tab; label: string; icon: string }[] = [
  { id: "dashboard", label: "Home", icon: "🏠" },
  { id: "presence", label: "Team", icon: "👥" },
  { id: "feed", label: "Feed", icon: "🌐" },
  { id: "tasks", label: "Tasks", icon: "📋" },
  { id: "ai", label: "AI Agent", icon: "🤖" },
  { id: "knowledge", label: "Graph", icon: "🧠" },
  { id: "search", label: "Search", icon: "🔎" },
  { id: "timeline", label: "Timeline", icon: "🕒" },
];

function Sidepanel() {
  const [activeTab, setActiveTab] = useState<Tab>("dashboard");
  const [sessionState, setSessionState] = useState<{
    ready: boolean;
    needsSignIn?: boolean;
    error?: string;
  } | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [signingIn, setSigningIn] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [startedAt] = useState(() => Date.now());
  const [nowTick, setNowTick] = useState(() => Date.now());

  // The panel is a page: without a reset the browser's default 8px body margin
  // leaves a white gutter around the dark UI, which reads as a clipped panel.
  useEffect(() => {
    const style = document.createElement("style");
    style.textContent = "html,body{margin:0;padding:0;background:#0b1220;color-scheme:dark}";
    document.head.appendChild(style);
    return () => {
      style.remove();
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    ensureSession().then((state) => {
      if (!cancelled) setSessionState(state);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  // While the backend is unreachable, keep trying on a backoff and keep the wait visible.
  useEffect(() => {
    if (!sessionState || sessionState.ready || sessionState.needsSignIn) return;
    const tick = setInterval(() => setNowTick(Date.now()), 1000);
    const retry = setTimeout(async () => {
      setAttempt((value) => value + 1);
      setNowTick(Date.now());
      const next = await ensureSession();
      setSessionState(next);
    }, retryDelayMs(attempt + 1));
    return () => {
      clearInterval(tick);
      clearTimeout(retry);
    };
  }, [sessionState, attempt]);

  const renderTabContent = () => {
    switch (activeTab) {
      case "dashboard":
        return <Dashboard />;
      case "presence":
        return <Team />;
      case "feed":
        return <Feed />;
      case "tasks":
        return <Tasks />;
      case "ai":
        return <AI />;
      case "knowledge":
        return <Knowledge />;
      case "search":
        return <Search />;
      case "timeline":
        return <Timeline />;
      default:
        return <Dashboard />;
    }
  };

  if (sessionState === null) {
    return (
      <div style={{ padding: "24px", color: "#94a3b8", fontFamily: "inherit" }}>Starting session…</div>
    );
  }

  if (sessionState.needsSignIn) {
    return (
      <div
        style={{
          padding: "24px",
          fontFamily: "inherit",
          color: "#f8fafc",
          backgroundColor: "#0f172a",
          height: "100vh",
          boxSizing: "border-box",
          display: "flex",
          flexDirection: "column",
          gap: "12px"
        }}>
        <h3 style={{ color: "#38bdf8", margin: 0 }}>Sign in to TeamOS</h3>
        <p style={{ fontSize: "13px", color: "#94a3b8", lineHeight: 1.5, margin: 0 }}>
          This backend uses Supabase accounts. Sign in with the account that belongs to your workspace.
        </p>
        <form
          onSubmit={async (event) => {
            event.preventDefault();
            setSigningIn(true);
            const next = await signIn(email.trim(), password);
            setPassword("");
            setSessionState(next);
            setSigningIn(false);
          }}
          style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <label style={{ fontSize: "12px", color: "#94a3b8" }} htmlFor="teamos-email">
            Email
          </label>
          <input
            id="teamos-email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            style={{
              backgroundColor: "#1e293b",
              border: "1px solid #334155",
              borderRadius: "6px",
              color: "#f8fafc",
              padding: "8px",
              fontSize: "13px"
            }}
          />
          <label style={{ fontSize: "12px", color: "#94a3b8" }} htmlFor="teamos-password">
            Password
          </label>
          <input
            id="teamos-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            style={{
              backgroundColor: "#1e293b",
              border: "1px solid #334155",
              borderRadius: "6px",
              color: "#f8fafc",
              padding: "8px",
              fontSize: "13px"
            }}
          />
          {sessionState.error && (
            <p role="alert" style={{ fontSize: "12px", color: "#fca5a5", margin: 0 }}>
              {sessionState.error}
            </p>
          )}
          <button
            type="submit"
            disabled={signingIn}
            style={{
              backgroundColor: signingIn ? "#475569" : "#0284c7",
              color: "white",
              border: "none",
              padding: "9px 12px",
              borderRadius: "6px",
              fontWeight: 600,
              cursor: signingIn ? "default" : "pointer"
            }}>
            {signingIn ? "Signing in..." : "Sign in"}
          </button>
        </form>
        <p style={{ fontSize: "11px", color: "#64748b", margin: 0, lineHeight: 1.5 }}>
          Your password goes straight to Supabase Auth and is not stored by the extension. Only the
          returned tokens are kept, in this browser profile.
        </p>
      </div>
    );
  }

  if (!sessionState.ready) {
    const status = coldStartStatus(attempt + 1, nowTick - startedAt);
    return (
      <div
        style={{
          padding: "24px",
          fontFamily: "inherit",
          color: "#f8fafc",
          backgroundColor: "#0f172a",
          height: "100vh",
          boxSizing: "border-box",
          display: "flex",
          flexDirection: "column",
          gap: "10px"
        }}>
        <h3 style={{ color: "#38bdf8", margin: 0 }}>{status.label}</h3>
        <p style={{ fontSize: "13px", color: "#cbd5e1", lineHeight: 1.5, margin: 0 }}>{status.detail}</p>
        <div
          role="progressbar"
          aria-valuetext={`Attempt ${status.attempt}, waited ${status.elapsedSeconds} seconds`}
          aria-valuenow={status.elapsedSeconds}
          aria-valuemin={0}
          aria-valuemax={60}
          style={{ height: "4px", borderRadius: "2px", backgroundColor: "#1e293b", overflow: "hidden" }}>
          <div
            style={{
              height: "100%",
              width: `${Math.min(100, (status.elapsedSeconds / 60) * 100)}%`,
              backgroundColor: "#38bdf8",
              transition: "width 1s linear"
            }}
          />
        </div>
        <p style={{ fontSize: "12px", color: "#94a3b8", lineHeight: 1.5, margin: 0 }}>{COLD_START_HINT}</p>
        {sessionState.error && (
          <p style={{ fontSize: "11px", color: "#64748b", margin: 0 }}>{sessionState.error}</p>
        )}
        <button
          type="button"
          onClick={async () => {
            setAttempt((value) => value + 1);
            setNowTick(Date.now());
            setSessionState(await ensureSession());
          }}
          style={{
            alignSelf: "flex-start",
            backgroundColor: "#0284c7",
            color: "white",
            border: "none",
            padding: "8px 14px",
            borderRadius: "6px",
            fontWeight: 600,
            cursor: "pointer"
          }}>
          Retry now
        </button>
      </div>
    );
  }

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        height: "100vh",
        backgroundColor: "#0f172a",
        color: "#f8fafc",
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
        boxSizing: "border-box",
        overflow: "hidden"
      }}>
      {/* Workspace Header */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "14px 16px",
          borderBottom: "1px solid #1e293b",
          backgroundColor: "#0f172a"
        }}>
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <span style={{ fontSize: "18px" }}>⚡</span>
          <span style={{ fontWeight: 700, fontSize: "16px", color: "#38bdf8" }}>TeamOS</span>
        </div>
        <div style={{ fontSize: "11px", color: "#94a3b8", backgroundColor: "#1e293b", padding: "4px 8px", borderRadius: "12px" }}>
          Active Session
        </div>
      </div>

      {/* Main Content Area */}
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          padding: "16px",
          boxSizing: "border-box"
        }}>
        {renderTabContent()}
      </div>

      {/* Bottom Navigation Bar */}
      <div
        style={{
          display: "flex",
          borderTop: "1px solid #1e293b",
          backgroundColor: "#0f172a",
          padding: "6px 2px"
        }}>
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              flex: "1 1 0",
              minWidth: 0,
              background: "none",
              border: "none",
              color: activeTab === tab.id ? "#38bdf8" : "#64748b",
              cursor: "pointer",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: "3px",
              fontSize: "10px",
              fontWeight: activeTab === tab.id ? 600 : 500,
              transition: "color 0.2s",
              padding: "2px 4px"
            }}>
            <span style={{ fontSize: "14px", lineHeight: 1 }}>{tab.icon}</span>
            <span style={{ fontSize: "9px", lineHeight: 1.1, whiteSpace: "nowrap" }}>{tab.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export default Sidepanel;
