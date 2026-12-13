import { useEffect, useRef } from "react";
import { connectWorkspaceSocket, getSession } from "@teamos/sdk";
import type { WorkspaceEvent } from "@teamos/types";

/** Falls back to the demo workspace when no session is loaded yet. */
export const DEMO_WORKSPACE_ID = "demo-workspace-123";

/**
 * Subscribes to the live workspace event stream for the lifetime of the
 * component. The socket reconnects with backoff on its own; `onResync` fires
 * after a reconnect so the caller can refetch state it missed while offline.
 */
export function useWorkspaceSocket(
  onEvent: (message: WorkspaceEvent) => void,
  onResync?: () => void
) {
  const handlerRef = useRef(onEvent);
  const resyncRef = useRef(onResync);
  handlerRef.current = onEvent;
  resyncRef.current = onResync;

  useEffect(() => {
    const workspaceId = getSession()?.workspaceId ?? DEMO_WORKSPACE_ID;
    const handle = connectWorkspaceSocket(
      workspaceId,
      (message) => handlerRef.current(message),
      { onResync: () => resyncRef.current?.() }
    );
    return () => handle.close();
  }, []);
}
