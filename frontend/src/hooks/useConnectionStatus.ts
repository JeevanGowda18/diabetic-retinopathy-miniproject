import { useCallback, useEffect, useState } from "react";

/**
 * Hook that tracks online/offline status and backend connectivity.
 *
 * Uses both the browser's navigator.onLine and periodic fetch checks to the
 * backend health endpoint to determine real connectivity.
 */
export function useConnectionStatus({
  enabled = true,
  checkIntervalMs = 10000,
}: {
  enabled?: boolean;
  checkIntervalMs?: number;
} = {}) {
  const [isOnline, setIsOnline] = useState<boolean | null>(null);
  const [isBackendReachable, setIsBackendReachable] = useState<boolean | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);

  const checkConnection = useCallback(async () => {
    if (!enabled) return;

    // Check browser online status
    const online = navigator.onLine;
    setIsOnline(online);

    // If browser says offline, backend is definitely unreachable
    if (!online) {
      setIsBackendReachable(false);
      setLastChecked(new Date());
      return;
    }

    // Browser is online - check if backend is reachable
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 3000);
      const res = await fetch("/api/health", {
        method: "GET",
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      clearTimeout(timer);
      setIsBackendReachable(res.ok);
    } catch {
      setIsBackendReachable(false);
    } finally {
      setLastChecked(new Date());
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return;

    // Initial check
    void checkConnection();

    // Listen for online/offline events
    const handleOnline = () => void checkConnection();
    const handleOffline = () => {
      setIsOnline(false);
      setIsBackendReachable(false);
      setLastChecked(new Date());
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    // Periodic re-check when online
    const timer = setInterval(() => {
      if (navigator.onLine) {
        void checkConnection();
      }
    }, checkIntervalMs);

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      clearInterval(timer);
    };
  }, [enabled, checkIntervalMs, checkConnection]);

  return {
    isOnline,
    isBackendReachable,
    lastChecked,
    checkConnection,
    isOffline: isOnline === false,
    isBackendUnreachable: isBackendReachable === false,
  };
}
