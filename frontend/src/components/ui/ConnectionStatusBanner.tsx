import React from "react";
import { WifiOff, Wifi, AlertTriangle } from "lucide-react";
import { useConnectionStatus } from "@/hooks/useConnectionStatus";

/**
 * Shows a connection status banner.
 *
 * - When online and backend reachable: nothing shown (returns null)
 * - When online but backend unreachable: amber warning
 * - When offline: red "OFFLINE MODE" banner
 */
export function ConnectionStatusBanner({
  className = "",
}: {
  className?: string;
}) {
  const {
    isOnline,
    isBackendReachable,
    lastChecked,
  } = useConnectionStatus();

  // Not checking yet - show nothing
  if (isOnline === null) return null;

  // Backend is healthy - show nothing
  if (isOnline === true && isBackendReachable === true) return null;

  return (
    <div
      className={`fixed top-0 left-0 right-0 z-50 p-2 pointer-events-auto ${className}`}
    >
      {isOnline === false ? (
        // Offline - no internet at all
        <div className="mx-auto max-w-md rounded-xl border border-rose-500/30 bg-rose-500/20 p-3 shadow-lg">
          <div className="flex items-start gap-2">
            <WifiOff size={16} className="text-rose-500 shrink-0 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-rose-900">
                OFFLINE MODE
              </h3>
              <p className="text-[11px] text-rose-800 mt-1">
                No internet connection. The app will continue working locally
                using cached data. Changes will sync when you reconnect.
              </p>
            </div>
          </div>
        </div>
      ) : (
        // Online but backend unreachable
        <div className="mx-auto max-w-md rounded-xl border border-amber-200 bg-amber-50 p-3 shadow-lg">
          <div className="flex items-start gap-2">
            <AlertTriangle size={16} className="text-amber-500 shrink-0 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-amber-900">
                Backend server unreachable
              </h3>
              <p className="text-[11px] text-amber-800 mt-1">
                The DR Vision AI backend is not responding. Some features may
                be limited. Please start the backend server or check your
                connection.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
