import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { Pick } from "../api/types";

/**
 * Shows the thumbs up/down prompt when the user comes back to the app.
 *
 * "Coming back" = the tab becomes visible again or the window regains focus (switching to a
 * desktop Spotify app and back only fires focus, not visibilitychange). The pending pick lives
 * on the server, so the prompt also appears after a reload or on another device.
 */
export function useReturnPrompt() {
  const [pending, setPending] = useState<Pick | null>(null);
  const [snoozedId, setSnoozedId] = useState<number | null>(null);
  const leftAt = useRef<number | null>(null);

  const check = useCallback(async () => {
    try {
      setPending(await api.pendingPick());
    } catch {
      /* backend unreachable; try again next time */
    }
  }, []);

  useEffect(() => {
    check(); // on first load (returning to the app later, or after a reload)

    const onLeave = () => {
      leftAt.current = Date.now();
    };
    const onReturn = () => {
      if (document.visibilityState !== "visible" || leftAt.current === null) return;
      leftAt.current = null;
      setSnoozedId(null); // they left and came back: ask again even if they said "not yet"
      check();
    };
    const onVisibility = () => (document.visibilityState === "hidden" ? onLeave() : onReturn());

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onLeave);
    window.addEventListener("focus", onReturn);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("blur", onLeave);
      window.removeEventListener("focus", onReturn);
    };
  }, [check]);

  const visible = pending && pending.id !== snoozedId ? pending : null;

  return {
    pending: visible,
    /** Close the prompt until the user leaves and comes back again. */
    snooze: () => pending && setSnoozedId(pending.id),
    rate: async (rating: "up" | "down") => {
      if (!pending) return null;
      const done = await api.ratePick(pending.id, rating);
      setPending(null);
      return done;
    },
    skip: async () => {
      if (!pending) return;
      await api.skipPick(pending.id);
      setPending(null);
    },
    refresh: check,
  };
}
