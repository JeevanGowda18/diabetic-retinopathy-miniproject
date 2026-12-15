import React from "react";
import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";

const TONES: Record<string, { text: string; bg: string; ring: string }> = {
  blue: { text: "text-[#7ab4f4]", bg: "bg-[#4f8cdb]/12", ring: "ring-[#4f8cdb]/20" },
  cyan: { text: "text-[#38d5f5]", bg: "bg-[#38d5f5]/10", ring: "ring-[#38d5f5]/20" },
  violet: { text: "text-violet-300", bg: "bg-violet-500/12", ring: "ring-violet-500/20" },
  emerald: { text: "text-emerald-300", bg: "bg-emerald-500/12", ring: "ring-emerald-500/20" },
  amber: { text: "text-amber-300", bg: "bg-amber-500/12", ring: "ring-amber-500/20" },
  rose: { text: "text-rose-300", bg: "bg-rose-500/12", ring: "ring-rose-500/20" },
};

export const StatCard: React.FC<{
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon: LucideIcon;
  tone?: keyof typeof TONES;
  delay?: number;
  onClick?: () => void;
}> = ({ label, value, hint, icon: Icon, tone = "blue", delay = 0, onClick }) => {
  const t = TONES[tone];
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay, ease: [0.22, 1, 0.36, 1] }}
      onClick={onClick}
      className={`drv-panel rounded-2xl p-5 ${onClick ? "cursor-pointer transition hover:border-[#4f8cdb]/40 hover:shadow-[0_0_24px_rgba(79,140,219,0.12)]" : ""}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-white">{value}</p>
          {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
        </div>
        <span className={`rounded-xl p-2.5 ring-1 ${t.bg} ${t.text} ${t.ring}`}>
          <Icon size={20} />
        </span>
      </div>
    </motion.div>
  );
};

export default StatCard;
