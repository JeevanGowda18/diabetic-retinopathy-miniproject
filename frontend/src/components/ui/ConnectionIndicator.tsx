import React from "react";
import { Globe, GlobeOff, ServerOff } from "lucide-react";
import { useConnectionStatus } from "@/hooks/useConnectionStatus";

/**
 * Compact Online / Offline indicator for the app header.
 *
 * Keeps the two signals visibly distinct:
 *   - green  "Online"                  → internet + local backend both up
 *   - amber  "Offline · Local server"  → no internet, local backend serving
 *   - red    "Server down"             → local backend unreachable
 *
 * Updates automatically (browser network events + periodic re-check).
 */
export function ConnectionIndicator({ className = "" }: { className?: string }) {
  const { isOnline, isBackendReachable } = useConnectionStatus();

  if (isOnline === null || isBackendReachable === null) {
    return (
      <span
        className={`hidden items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-2 py-1 text-[10px] font-medium text-slate-400 sm:inline-flex ${className}`}
        title="Checking connection status…"
      >
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-slate-500" />
        Checking…
      </span>
    );
  }

  const state =
    isBackendReachable && isOnline
      ? {
          label: "Online",
          dot: "bg-emerald-500",
          text: "text-emerald-400",
          border: "border-emerald-500/30",
          title: "Internet connection available and local server responding.",
          Icon: Globe,
        }
      : isBackendReachable && !isOnline
      ? {
          label: "Offline · Local server",
          dot: "bg-amber-500",
          text: "text-amber-400",
          border: "border-amber-500/30",
          title:
            "No internet connection. The local server is running — screening, " +
            "AI prediction and reports work normally. Email and remote sync unavailable.",
          Icon: GlobeOff,
        }
      : {
          label: "Server down",
          dot: "bg-rose-500",
          text: "text-rose-400",
          border: "border-rose-500/30",
          title:
            "The local DR Vision AI backend is not responding. Run launch-dr-vision-ai.bat.",
          Icon: ServerOff,
        };

  const { label, dot, text, border, title, Icon } = state;

  return (
    <span
      className={`hidden items-center gap-1.5 rounded-lg border ${border} bg-white/[0.04] px-2 py-1 text-[10px] font-medium ${text} sm:inline-flex ${className}`}
      title={title}
      data-testid="connection-indicator"
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      <Icon size={12} />
      {label}
    </span>
  );
}

export default ConnectionIndicator;
