import React from "react";

type BadgeProps = {
  variant?: "success" | "warning" | "danger" | "info" | "neutral" | "violet";
  children: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
};

const STYLES: Record<string, string> = {
  success: "bg-emerald-500/12 text-emerald-300 border-emerald-500/25",
  warning: "bg-amber-500/12 text-amber-200 border-amber-500/25",
  danger: "bg-rose-500/12 text-rose-200 border-rose-500/25",
  info: "bg-[#264b79]/35 text-[#9ec1ea] border-[#4f8cdb]/30",
  violet: "bg-violet-500/12 text-violet-200 border-violet-500/25",
  neutral: "bg-white/[0.06] text-slate-300 border-white/10",
};

export const Badge: React.FC<BadgeProps> = ({ variant = "neutral", children, icon, className = "" }) => (
  <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${STYLES[variant]} ${className}`}>
    {icon}
    {children}
  </span>
);

/**
 * Maps a doctor-review workflow status to a badge colour.
 *
 * The six Stage 4 states are: pending, in_progress, confirmed, modified,
 * rejected and recapture_required. The same mapping is used in the patient
 * record, the screening history, the review workspace and the reports.
 */
export function reviewBadgeVariant(status: string): BadgeProps["variant"] {
  switch (status) {
    case "confirmed":
      return "success";
    case "rejected":
      return "danger";
    case "recapture_required":
      return "danger";
    case "modified":
      return "violet";
    case "in_progress":
      return "info";
    case "pending":
    default:
      return "warning";
  }
}

export default Badge;
