import { useCallback, useEffect, useState } from "react";
import { checkBackendHealth } from "@/api/client";

/**
 * Hook that tracks backend connectivity and provides retry logic with
 * exponential backoff.
 *
 * Usage:
 *   const { isHealthy, isChecking, error, checkNow, retryCount, maxRetries } = useBackendStatus();
 */
export function useBackendStatus({
  enabled = true,
  initialCheck = true,
  maxRetries = 20,
  baseDelayMs = 1500,
  maxDelayMs = 10000,
}: {
  enabled?: boolean;
  initialCheck?: boolean;
  maxRetries?: number;
  baseDelayMs?: number;
  maxDelayMs?: number;
} = {}) {
  const [isHealthy, setIsHealthy] = useState<boolean | null>(null);
  const [isChecking, setIsChecking] = useState(false);
  const [lastError, setLastError] = useState<string | null>(null);
  const [retryCount, setRetryCount] = useState(0);

  const checkNow = useCallback(async () => {
    if (!enabled) return;
    setIsChecking(true);
    setLastError(null);
    try {
      const healthy = await checkBackendHealth();
      setIsHealthy(healthy);
      if (!healthy) setLastError("Backend is not responding. Please wait or retry.");
    } catch (err: any) {
      setIsHealthy(false);
      setLastError(err?.message || "Backend connection failed.");
    } finally {
      setIsChecking(false);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled || !initialCheck) return;
    let cancelled = false;

    (async () => {
      for (let attempt = 1; attempt <= maxRetries; attempt++) {
        if (cancelled) return;
        setRetryCount(attempt);
        setIsChecking(true);

        const healthy = await checkBackendHealth();
        setIsHealthy(healthy);
        setIsChecking(false);

        if (healthy) {
          setLastError(null);
          return;
        }

        setLastError(
          `Backend is not responding. Retry attempt ${attempt} of ${maxRetries}.`
        );

        if (attempt < maxRetries) {
          const delayMs = Math.min(
            baseDelayMs * Math.pow(1.5, attempt - 1),
            maxDelayMs
          );
          await new Promise((r) => setTimeout(r, delayMs));
        }
      }

      if (!cancelled && !isHealthy) {
        setIsChecking(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [enabled, initialCheck, maxRetries, baseDelayMs, maxDelayMs]);

  // Periodic re-check when unhealthy
  useEffect(() => {
    if (!enabled || isHealthy || retryCount >= maxRetries) return;
    const timer = setInterval(() => {
      checkNow();
    }, Math.min(baseDelayMs * 2, maxDelayMs));
    return () => clearInterval(timer);
  }, [enabled, isHealthy, retryCount, maxRetries, checkNow, baseDelayMs, maxDelayMs]);

  return {
    isHealthy,
    isChecking,
    lastError,
    checkNow,
    retryCount,
    maxRetries,
  };
}
