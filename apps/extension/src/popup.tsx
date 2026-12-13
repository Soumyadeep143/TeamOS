import React, { useEffect, useState } from "react";

function IndexPopup() {
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const style = document.createElement("style");
    style.textContent = "html,body{margin:0;padding:0;background:#0b1220;color-scheme:dark}";
    document.head.appendChild(style);
    return () => {
      style.remove();
    };
  }, []);

  /**
   * Opens the panel through the browser's own side panel API. An earlier build messaged a
   * content script that injected the panel as an iframe into whatever page you were on.
   * That needed the panel page listed as web accessible on every site, which let any web
   * page embed it, and it left a script running in every tab. The side panel API needs
   * neither.
   */
  const openSidePanel = () => {
    setError(null);
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      const activeTab = tabs[0];
      if (!activeTab?.windowId) {
        setError("No active window to open the panel in.");
        return;
      }
      if (!chrome.sidePanel?.open) {
        setError("This browser does not support the side panel API.");
        return;
      }
      chrome.sidePanel.open({ windowId: activeTab.windowId }).catch((cause: unknown) => {
        setError(cause instanceof Error ? cause.message : "Could not open the side panel.");
      });
    });
  };

  return (
    <div
      style={{
        width: "300px",
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
        padding: "16px",
        backgroundColor: "#0f172a",
        color: "#f8fafc",
        boxSizing: "border-box"
      }}>
      <h3 style={{ marginTop: 0, color: "#38bdf8" }}>TeamOS</h3>
      <p style={{ fontSize: "14px", color: "#94a3b8" }}>AI-powered browser extension for teams.</p>
      <button
        onClick={openSidePanel}
        style={{
          width: "100%",
          backgroundColor: "#0284c7",
          color: "white",
          border: "none",
          padding: "8px 12px",
          borderRadius: "4px",
          cursor: "pointer",
          fontWeight: 600
        }}>
        Open Side Panel
      </button>
      {error ? (
        <p role="alert" style={{ fontSize: "13px", color: "#fca5a5", marginBottom: 0 }}>
          {error}
        </p>
      ) : null}
    </div>
  );
}

export default IndexPopup;
