import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { Pick } from "../api/types";

/**
 * The item you last opened in a service and haven't logged or dismissed (the "pending pick").
 *
 * The app shows it as a small banner, never a popup, so you can log it whenever you like. It
 * lives on the server, so it survives a reload or switching devices. Opening another item
 * replaces it; dismissing it clears it for good.
 */
export function usePendingPick() {
  const [pending, setPending] = useState<Pick | null>(null);

  const refresh = useCallback(async () => {
    try {
      setPending(await api.pendingPick());
    } catch {
      /* backend unreachable; try again next time */
    }
  }, []);

  useEffect(() => {
    refresh();
    // Coming back from the service is when you'd want to log it, so look again then.
    const onVisible = () => document.visibilityState === "visible" && refresh();
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [refresh]);

  const dismiss = async () => {
    if (!pending) return;
    const pick = pending;
    setPending(null);
    await api.skipPick(pick.id).catch(() => setPending(pick));
  };

  return { pending, refresh, dismiss };
}
