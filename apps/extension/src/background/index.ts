import iconUrl from "url:../../assets/icon.png";
import { setSession, shareContext, updateMemberPresence } from "@teamos/sdk";
import { presenceActivity } from "../presence";
import { createPresenceScheduler } from "../presence-scheduler";

declare const chrome: any;


// Set up Context Menus on install
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "share-page",
    title: "Share entire page to Team",
    contexts: ["page"]
  });

  chrome.contextMenus.create({
    id: "share-selection",
    title: "Share selected text to Team",
    contexts: ["selection"]
  });
});

// Broadcast active tab details to backend
let lastUrl = "";
let lastTitle = "";

/**
 * The background worker runs in its own context, so the session the panel stored has
 * to be loaded here too. Without this the worker posted presence as a fixed "user-1",
 * which is wrong the moment a real account signs in: the backend would refuse it, or
 * worse, attribute one person's activity to another.
 */
async function loadSession(): Promise<string | null> {
  try {
    const stored = await chrome.storage.local.get("teamos.session");
    const session = stored?.["teamos.session"];
    if (!session?.accessToken) {
      setSession(null);
      return null;
    }
    setSession(session);
    return session.userId ?? null;
  } catch {
    return null;
  }
}

chrome.storage.onChanged.addListener((changes: any, area: string) => {
  if (area === "local" && changes["teamos.session"]) {
    loadSession();
  }
});

async function updatePresence(url: string, title: string) {
  const activity = presenceActivity(url);
  if (!activity) {
    return;
  }

  const userId = await loadSession();
  if (!userId) {
    // No session yet: there is nobody to attribute this to, and the backend would
    // refuse the call anyway.
    return;
  }

  try {
    await updateMemberPresence(userId, {
      current_activity: activity.currentActivity,
      status: "online"
    });
  } catch (error) {
    console.error("Error updating presence:", error);
  }
}

// Listen for tab activation changes
chrome.tabs.onActivated.addListener((activeInfo: any) => {
  chrome.tabs.get(activeInfo.tabId, (tab: any) => {
    if (chrome.runtime.lastError || !tab) return;
    if (tab.url && (tab.url !== lastUrl || tab.title !== lastTitle)) {
      lastUrl = tab.url;
      lastTitle = tab.title || "";
      debounceUpdate(lastUrl, lastTitle);
    }
  });
});

// Listen for tab updates (e.g. navigation)
chrome.tabs.onUpdated.addListener((tabId: number, changeInfo: any, tab: any) => {
  if (changeInfo.status === "complete" && tab.active) {
    if (tab.url && (tab.url !== lastUrl || tab.title !== lastTitle)) {
      lastUrl = tab.url;
      lastTitle = tab.title || "";
      debounceUpdate(lastUrl, lastTitle);
    }
  }
});

const presenceScheduler = createPresenceScheduler((activity) => {
  updatePresence(activity.url, activity.title);
}, 3000);

function debounceUpdate(url: string, title: string) {
  presenceScheduler.schedule(url, title);
}

// Captures a screenshot of the currently visible tab (FR-9, FR-61). Fails
// silently on restricted pages (chrome://, PDF viewer, etc) since
// captureVisibleTab throws there — sharing should still proceed without one.
async function captureScreenshot(windowId: number): Promise<string | undefined> {
  try {
    return await chrome.tabs.captureVisibleTab(windowId, { format: "jpeg", quality: 70 });
  } catch (error) {
    console.warn("Screenshot capture unavailable for this page:", error);
    return undefined;
  }
}

// Handle Context Menu clicks
chrome.contextMenus.onClicked.addListener(async (info: any, tab: any) => {
  if (!tab?.url) return;

  const type = info.menuItemId === "share-selection" ? "highlight" : "page";
  const title = tab.title || "Shared Page";
  const textContent = info.selectionText || "";
  const screenshot = await captureScreenshot(tab.windowId);

  try {
    await shareContext({
      type,
      title,
      url: tab.url,
      text_content: textContent,
      metadata: screenshot ? { screenshot } : undefined
    });

    chrome.notifications.create({
      type: "basic",
      iconUrl,
      title: "TeamOS Shared!",
      message: `Successfully shared ${type === "highlight" ? "highlighted text" : "webpage"} to the team.`
    });
  } catch (error) {
    console.error("Error sharing context menu:", error);
  }
});
