import React from "react";
import { WifiOff, Wifi, AlertTriangle, ServerOff } from "lucide-react";
import { useConnectionStatus } from "@/hooks/useConnectionStatus";

/**
 * Shows a connection status banner that keeps INTERNET and LOCAL BACKEND
 * status separate:
 *
 * - Internet OK + backend OK          → nothing shown
 * - Internet OFF  + backend OK        → neutral "Offline mode" banner that
 *                                       confirms local features keep working
 * - Internet OK  + backend unreachable → amber warning
 * - Internet OFF + backend unreachable → red banner (backend not running)
 */
export function ConnectionStatusBanner({
  className = "",
}: {
  className?: string;
}) {
  const {
    isOnline,
    isBackendReachable,
  } = useConnectionStatus();

  // Not checking yet - show nothing
  if (isOnline === null || isBackendReachable === null) return null;

  // Everything needed is available - show nothing
  if (isOnline === true && isBackendReachable === true) return null;

  return (
    <div
      className={`fixed top-0 left-0 right-0 z-50 p-2 pointer-events-auto ${className}`}
      role="status"
      aria-live="polite"
    >
      {isOnline === false && isBackendReachable === true ? (
        // No internet, but the LOCAL backend is serving this page right now:
        // this is the supported offline mode, not an error.
        <div className="mx-auto max-w-md rounded-xl border border-sky-500/30 bg-sky-50/95 p-3 shadow-lg">
          <div className="flex items-start gap-2">
            <WifiOff size={16} className="text-sky-600 shrink-0 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-sky-900">
                OFFLINE MODE — LOCAL SERVER ACTIVE
              </h3>
              <p className="text-[11px] text-sky-800 mt-1">
                No internet connection. Screening, AI prediction, Grad-CAM,
                patients and PDF reports all work normally on this machine.
                Email delivery and remote synchronization are unavailable
                while offline.
              </p>
            </div>
          </div>
        </div>
      ) : isOnline === false && isBackendReachable === false ? (
        // No internet AND no local backend: the launcher is not running.
        <div className="mx-auto max-w-md rounded-xl border border-rose-500/30 bg-rose-500/20 p-3 shadow-lg">
          <div className="flex items-start gap-2">
            <ServerOff size={16} className="text-rose-500 shrink-0 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-rose-900">
                LOCAL SERVER NOT RUNNING
              </h3>
              <p className="text-[11px] text-rose-800 mt-1">
                No internet connection and the local DR Vision AI backend is
                not responding. Run <b>launch-dr-vision-ai.bat</b> to start
                the local server — internet access is not required.
              </p>
            </div>
          </div>
        </div>
      ) : (
        // Internet OK but backend unreachable
        <div className="mx-auto max-w-md rounded-xl border border-amber-200 bg-amber-50 p-3 shadow-lg">
          <div className="flex items-start gap-2">
            <AlertTriangle size={16} className="text-amber-500 shrink-0 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-amber-900">
                <Wifi size={12} className="inline mr-1" />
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
