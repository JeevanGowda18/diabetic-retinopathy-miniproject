import React from "react";
import { motion } from "framer-motion";
import { Check, Loader2 } from "lucide-react";

const STAGES = [
  { key: 1, titleKey: "stage1", textKey: "stage1Text" },
  { key: 2, titleKey: "stage2", textKey: "stage2Text" },
  { key: 3, titleKey: "stage3", textKey: "stage3Text" },
  { key: 4, titleKey: "stage4", textKey: "stage4Text" },
  { key: 5, titleKey: "stage5", textKey: "stage5Text" },
  { key: 6, titleKey: "stage6", textKey: "stage6Text" },
] as const;

export const EyeScanAnimation: React.FC<{
  imageUrl: string | null;
  stage: number;
  elapsedMs: number;
  t: any;
}> = ({ imageUrl, stage, elapsedMs, t }) => {
  const seconds = (elapsedMs / 1000).toFixed(1);
  const progress = Math.min(100, (stage / 6) * 100);

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_1.05fr] lg:items-center">
      <div className="relative mx-auto aspect-square w-full max-w-[360px]">
        <div className="absolute inset-0 rounded-full bg-[#38d5f5]/10 blur-3xl" />
        <div className="absolute inset-3 rounded-full border border-[#4f8cdb]/25" />
        <div className="absolute inset-8 rounded-full border border-dashed border-[#4f8cdb]/20 drv-spin-slow" />
        <div className="absolute inset-14 rounded-full border border-[#38d5f5]/15" />
        <div className="drv-retina-frame absolute inset-[52px] border border-[#4f8cdb]/40 bg-[#0a0f1c]">
          {imageUrl ? (
            <img src={imageUrl} alt="" className="h-full w-full object-cover opacity-90" />
          ) : (
            <div className="h-full w-full bg-[radial-gradient(circle_at_50%_45%,#5a2a16,#220d09_70%,#0b1020)]" />
          )}
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,transparent_35%,rgba(5,8,16,0.65)_100%)]" />
          <div className="drv-scanline" />
          <div className="absolute inset-0 rounded-full drv-ring-pulse border-2 border-[#38d5f5]/40" />
          {/* neural nodes */}
          <svg viewBox="0 0 200 200" className="absolute inset-0 h-full w-full opacity-60" aria-hidden>
            <g stroke="#38d5f5" strokeWidth="0.5" opacity="0.45">
              <path d="M40 60 100 40 160 64M40 60 70 110 100 150 130 110 160 64M70 110 40 150M130 110 160 150M100 40 100 150" />
            </g>
            {[
              [40, 60], [100, 40], [160, 64], [70, 110], [130, 110], [40, 150], [100, 150], [160, 150],
            ].map(([x, y], i) => (
              <circle key={i} cx={x} cy={y} r="2.6" fill="#38d5f5" opacity={0.4 + (i % 3) * 0.2}>
                <animate attributeName="opacity" values="0.25;0.95;0.25" dur={`${2 + (i % 4) * 0.5}s`} repeatCount="indefinite" />
              </circle>
            ))}
          </svg>
        </div>

        <div className="absolute -bottom-2 left-1/2 -translate-x-1/2 rounded-full border border-white/10 bg-[#0f1a2e]/95 px-4 py-1.5 text-[11px] font-semibold text-slate-300 shadow-xl">
          {t.scanning.elapsed}: <span className="font-mono text-[#38d5f5]">{seconds}s</span>
        </div>
      </div>

      <div>
        <div className="mb-5">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <span>{t.scanning.title}</span>
            <span className="font-mono text-[#7ab4f4]">{Math.round(progress)}%</span>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
            <motion.div
              className="h-full rounded-full bg-gradient-to-r from-[#4f8cdb] to-[#38d5f5]"
              animate={{ width: `${progress}%` }}
              transition={{ duration: 0.5, ease: "easeOut" }}
            />
          </div>
        </div>

        <div className="space-y-2">
          {STAGES.map((s) => {
            const done = stage > s.key;
            const active = stage === s.key;
            return (
              <div
                key={s.key}
                className={`flex items-start gap-3 rounded-xl border px-3.5 py-2.5 transition-all ${
                  active
                    ? "border-[#38d5f5]/35 bg-[#38d5f5]/[0.07]"
                    : done
                      ? "border-emerald-500/20 bg-emerald-500/[0.04]"
                      : "border-white/[0.05] bg-white/[0.015] opacity-60"
                }`}
              >
                <span
                  className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px] font-bold ${
                    done
                      ? "border-emerald-400/40 bg-emerald-500/20 text-emerald-300"
                      : active
                        ? "border-[#38d5f5]/50 bg-[#38d5f5]/15 text-[#8fe7f8]"
                        : "border-white/10 bg-white/[0.03] text-slate-600"
                  }`}
                >
                  {done ? <Check size={11} /> : active ? <Loader2 size={11} className="animate-spin" /> : s.key}
                </span>
                <div>
                  <p className={`text-xs font-semibold ${active ? "text-white" : done ? "text-emerald-200" : "text-slate-400"}`}>
                    {t.scanning[s.titleKey]}
                  </p>
                  <p className="mt-0.5 text-[11px] leading-snug text-slate-500">{t.scanning[s.textKey]}</p>
                </div>
              </div>
            );
          })}
        </div>

        <p className="mt-4 rounded-xl border border-amber-500/20 bg-amber-500/[0.06] px-3.5 py-2.5 text-[11px] leading-relaxed text-amber-200/80">
          {t.scanning.visualizationNote}
        </p>
        <p className="mt-2 text-center text-[11px] text-slate-500">{stage >= 6 ? t.scanning.backendDone : t.scanning.backendWaiting}</p>
      </div>
    </div>
  );
};

export default EyeScanAnimation;
