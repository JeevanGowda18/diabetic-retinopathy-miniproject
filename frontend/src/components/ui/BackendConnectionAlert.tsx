import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { useBackendStatus } from "@/hooks/useBackendStatus";

/**
 * Shows a professional connection-status message when the backend is unavailable.
 * Includes automatic retry with exponential backoff and a manual retry button.
 *
 * Props:
 *   className - additional Tailwind classes
 */
export function BackendConnectionAlert({
  className = "",
}: {
  className?: string;
}) {
  const { isHealthy, isChecking, lastError, checkNow, retryCount, maxRetries } = useBackendStatus({
    enabled: true,
    initialCheck: true,
    maxRetries: 20,
    baseDelayMs: 1500,
    maxDelayMs: 10000,
  });

  // Backend is healthy — show nothing
  if (isHealthy === true) return null;

  // Still checking for the first time — show a brief loading state
  if (isHealthy === null && isChecking) {
    return (
      <div
        className={`fixed top-0 left-0 right-0 z-50 p-4 pointer-events-auto ${
          className
        }`}
      >
        <div className="mx-auto max-w-md rounded-xl border border-blue-200 bg-blue-50 p-4 shadow-lg">
          <div className="flex items-start gap-3">
            <div className="w-5 h-5 text-blue-500 shrink-0 mt-0.5 animate-pulse" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-blue-900">
                Starting backend server…
              </h3>
              <p className="text-xs text-blue-800 mt-1">
                Please wait while DR Vision AI initializes.
              </p>
            </div>
          </div>
          <div className="mt-3 flex items-center gap-2">
            <span className="text-xs text-blue-600 animate-pulse">
              Connecting… attempt {retryCount} of {maxRetries}
            </span>
          </div>
        </div>
      </div>
    );
  }

  // Backend is unavailable — show error with retry
  return (
    <div
      className={`fixed top-0 left-0 right-0 z-50 p-4 pointer-events-auto ${
        className
      }`}
    >
      <div className="mx-auto max-w-md rounded-xl border border-amber-200 bg-amber-50 p-4 shadow-lg">
        <div className="flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-amber-900">
              Backend server not available
            </h3>
            <p className="text-xs text-amber-800 mt-1">
              {lastError ?? "The DR Vision AI backend is not responding yet."}
            </p>
          </div>
        </div>
        <div className="mt-3 flex items-center gap-2">
          {isChecking ? (
            <span className="text-xs text-amber-600 animate-pulse">
              Retrying automatically… attempt {retryCount} of {maxRetries}
            </span>
          ) : null}
          {retryCount >= maxRetries ? (
            <button
              type="button"
              onClick={checkNow}
              className="inline-flex items-center gap-1 text-xs font-medium text-amber-700 hover:text-amber-900 hover:underline"
            >
              <RefreshCw size={14} /> Try again
            </button>
          ) : null}
          <button
            type="button"
            onClick={checkNow}
            className="ml-2 inline-flex items-center gap-1 text-xs font-medium text-amber-700 hover:text-amber-900 hover:underline"
          >
            <RefreshCw size={14} /> Retry now
          </button>
        </div>
        {retryCount >= maxRetries && (
          <div className="mt-3">
            <p className="text-[10px] text-amber-600">
              If the problem persists, close all terminal windows and restart
              the application using the DR Vision AI launcher.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
