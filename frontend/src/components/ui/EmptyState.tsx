import React from "react";
import type { LucideIcon } from "lucide-react";

export const EmptyState: React.FC<{
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: React.ReactNode;
}> = ({ icon: Icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-white/10 bg-white/[0.015] px-6 py-14 text-center">
    <span className="rounded-2xl border border-white/10 bg-white/[0.04] p-3 text-[#7ab4f4]">
      <Icon size={26} />
    </span>
    <h3 className="text-base font-semibold text-white">{title}</h3>
    {description && <p className="max-w-md text-sm text-slate-400">{description}</p>}
    {action && <div className="mt-2">{action}</div>}
  </div>
);

export default EmptyState;
