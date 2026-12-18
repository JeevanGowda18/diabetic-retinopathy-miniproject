import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Hook that tracks INTERNET connectivity and LOCAL BACKEND connectivity
 * separately — they are independent signals and must never be confused:
 *
 *   - Internet:      does this machine have outbound internet access?
 *                    (navigator.onLine + a real probe to a public endpoint)
 *   - Local backend: is the Flask server on this machine responding?
 *                    (always probed directly, even when offline, because
 *                    localhost works fine without Wi-Fi)
 *
 * When internet is down but Flask is running locally, `isOnline` is false
 * while `isBackendReachable` is true — the app stays fully usable.
 */

// Public endpoints used only to verify outbound connectivity (HTTP 204).
// Two independent targets are tried so one cold-start/timeout/DNS hiccup
// cannot produce a false "offline" report.
const INTERNET_PROBE_URLS = [
  "https://www.gstatic.com/generate_204",
  "https://cp.cloudflare.com/generate_204",
];
const INTERNET_PROBE_TIMEOUT_MS = 4000;
const BACKEND_PROBE_TIMEOUT_MS = 3000;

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
  const inFlight = useRef(false);

  const checkBackend = useCallback(async (): Promise<boolean> => {
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), BACKEND_PROBE_TIMEOUT_MS);
      const res = await fetch("/api/health", {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: controller.signal,
      });
      clearTimeout(timer);
      return res.ok;
    } catch {
      return false;
    }
  }, []);

  const checkInternet = useCallback(async (): Promise<boolean> => {
    // navigator.onLine === false means the OS reports no network at all.
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      return false;
    }
    for (const url of INTERNET_PROBE_URLS) {
      try {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), INTERNET_PROBE_TIMEOUT_MS);
        // no-cors: any response (even opaque) proves the network is reachable;
        // a thrown error means this target is not usable — try the next one.
        await fetch(url, {
          method: "HEAD",
          mode: "no-cors",
          cache: "no-store",
          signal: controller.signal,
        });
        clearTimeout(timer);
        return true;
      } catch {
        continue;
      }
    }
    // All targets failed while the OS claims a network exists: treat as no
    // usable internet (e.g. Wi-Fi connected to a router without WAN).
    return false;
  }, []);

  const checkConnection = useCallback(async () => {
    if (!enabled || inFlight.current) return;
    inFlight.current = true;
    try {
      // Both probes run independently. The backend probe does NOT depend on
      // internet availability — a local Flask server must be detected even
      // when Wi-Fi is disabled.
      const [internet, backend] = await Promise.all([
        checkInternet(),
        checkBackend(),
      ]);
      setIsOnline(internet);
      setIsBackendReachable(backend);
      setLastChecked(new Date());
    } finally {
      inFlight.current = false;
    }
  }, [enabled, checkInternet, checkBackend]);

  useEffect(() => {
    if (!enabled) return;

    // Initial check
    void checkConnection();

    // Browser network events trigger an immediate re-check of BOTH signals
    const handleOnline = () => void checkConnection();
    const handleOffline = () => {
      setIsOnline(false);
      // The local backend may still be up: re-probe it instead of assuming.
      void checkConnection();
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    // Periodic re-check — always runs, regardless of navigator.onLine, so the
    // local backend stays correctly reported while offline.
    const timer = setInterval(() => {
      void checkConnection();
    }, checkIntervalMs);

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      clearInterval(timer);
    };
  }, [enabled, checkIntervalMs, checkConnection]);

  return {
    /** Internet availability (independent of the local backend). */
    isOnline,
    /** Local Flask backend availability (probed even while offline). */
    isBackendReachable,
    lastChecked,
    checkConnection,
    isOffline: isOnline === false,
    isBackendUnreachable: isBackendReachable === false,
    // Explicit aliases used by newer call sites:
    internetOnline: isOnline,
    backendReachable: isBackendReachable,
  };
}
