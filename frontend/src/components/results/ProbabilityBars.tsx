import React from "react";
import { motion } from "framer-motion";
import { CLASS_COLORS, pct } from "@/utils/format";

export const ProbabilityBars: React.FC<{
  probabilities: number[];
  labels: string[];
  predicted: number;
}> = ({ probabilities, labels, predicted }) => (
  <div className="space-y-3">
    {labels.map((label, i) => {
      const value = Number(probabilities?.[i] ?? 0);
      const isPred = i === predicted;
      return (
        <div key={label}>
          <div className="mb-1 flex items-center justify-between text-xs">
            <span className={`flex items-center gap-2 ${isPred ? "font-semibold text-white" : "text-slate-400"}`}>
              <span className="h-2 w-2 rounded-full" style={{ background: CLASS_COLORS[i] }} />
              {label}
              {isPred && <span className="rounded bg-white/10 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-slate-300">AI</span>}
            </span>
            <span className={`font-mono ${isPred ? "text-white" : "text-slate-500"}`}>{pct(value)}</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-white/[0.06]">
            <motion.div
              className="h-full rounded-full"
              style={{ background: CLASS_COLORS[i], opacity: isPred ? 1 : 0.45 }}
              initial={{ width: 0 }}
              animate={{ width: `${Math.max(0, Math.min(100, value * 100))}%` }}
              transition={{ duration: 0.7, delay: i * 0.05, ease: [0.22, 1, 0.36, 1] }}
            />
          </div>
        </div>
      );
    })}
  </div>
);

export default ProbabilityBars;
