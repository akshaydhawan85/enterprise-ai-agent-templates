import { useEffect, useRef } from "react";

/**
 * Calls `callback` every `intervalMs` milliseconds while `enabled` is true.
 * Fires once immediately on mount, then at the specified interval.
 * Automatically cleans up on unmount or when disabled.
 */
export function usePolling(
  callback: () => void | Promise<void>,
  intervalMs: number,
  enabled: boolean = true,
): void {
  const savedCallback = useRef(callback);

  // Keep the latest callback in the ref so the interval always calls the
  // most up-to-date version without restarting the timer.
  useEffect(() => {
    savedCallback.current = callback;
  }, [callback]);

  useEffect(() => {
    if (!enabled) return;

    let cancelled = false;
    const tick = async () => {
      if (cancelled) return;
      try {
        await savedCallback.current();
      } catch {
        // Swallow errors so the polling loop keeps running.
      }
    };

    tick();
    const id = setInterval(tick, intervalMs);

    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [intervalMs, enabled]);
}
