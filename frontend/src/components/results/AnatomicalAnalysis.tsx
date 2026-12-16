import React, { useState } from "react";
import { Eye, ScanEye, Layers, Info, ShieldAlert } from "lucide-react";
import { AuthedImage } from "@/components/ui/AuthedImage";
import { useI18n } from "@/i18n/I18nProvider";

/**
 * Anatomical CV Analysis — Retinal landmark reference overlay.
 *
 * Shows standard retinal anatomy landmarks (optic disc, macula, fovea,
 * vascular arcades) as an SVG overlay on the fundus image, displayed
 * alongside the existing Grad-CAM heatmap.
 *
 * IMPORTANT: This is an educational reference only. The landmark positions
 * are approximate guide markers and are NOT AI-generated, NOT a diagnosis,
 * and NOT a substitute for clinical examination. Nothing here modifies the
 * model, Grad-CAM, or image preprocessing.
 */
type Landmark = {
  id: string;
  label: string;
  cx: number; // percent 0-100
  cy: number; // percent 0-100
  color: string;
  description: string;
};

const LANDMARKS: Landmark[] = [
  {
    id: "optic-disc",
    label: "Optic Disc",
    cx: 78,
    cy: 50,
    color: "#fbbf24",
    description: "Optic nerve head — where blood vessels enter and exit the eye.",
  },
  {
    id: "macula",
    label: "Macula",
    cx: 45,
    cy: 50,
    color: "#38d5f5",
    description: "Central retinal area responsible for sharp, detailed vision.",
  },
  {
    id: "fovea",
    label: "Fovea",
    cx: 42,
    cy: 50,
    color: "#8a5cf0",
    description: "Center of the macula — sharpest point of vision.",
  },
  {
    id: "superior-arcade",
    label: "Superior Vascular Arcade",
    cx: 60,
    cy: 32,
    color: "#34d399",
    description: "Upper arc of retinal blood vessels.",
  },
  {
    id: "inferior-arcade",
    label: "Inferior Vascular Arcade",
    cx: 60,
    cy: 68,
    color: "#34d399",
    description: "Lower arc of retinal blood vessels.",
  },
  {
    id: "temporal-edge",
    label: "Temporal Edge",
    cx: 30,
    cy: 50,
    color: "#fb923c",
    description: "Outer (temporal) boundary of the visible retina.",
  },
];

export const AnatomicalAnalysis: React.FC<{
  imageUrl: string | null;
  alt: string;
  unavailableText: string;
}> = ({ imageUrl, alt, unavailableText }) => {
  const { t } = useI18n();
  const [activeLandmark, setActiveLandmark] = useState<string | null>(null);
  const [overlayEnabled, setOverlayEnabled] = useState(true);

  const landmark = activeLandmark ? LANDMARKS.find((l) => l.id === activeLandmark) : null;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <button
          onClick={() => setOverlayEnabled((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-2.5 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-white/[0.08] hover:text-white"
          aria-label="Toggle anatomical overlay"
        >
          <Eye size={13} />
          {overlayEnabled ? t.anatomy.hideAnatomy : t.anatomy.showAnatomy}
        </button>
        <span className="inline-flex items-center gap-1 rounded-md bg-[#264b79]/20 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-[#9ec1ea]">
          <Info size={10} className="text-[#38d5f5]" /> {t.anatomy.referenceOnly}
        </span>
      </div>

      <div className="relative mx-auto aspect-square w-full max-w-[420px] overflow-hidden rounded-2xl border border-white/10 bg-[#05070f]">
        <AuthedImage path={imageUrl} alt={alt} className="absolute inset-0 h-full w-full object-cover" fallbackText={unavailableText} />

        {overlayEnabled && (
          <>
            {/* Landmark pins */}
            {LANDMARKS.map((l) => (
              <button
                key={l.id}
                onClick={() => setActiveLandmark(activeLandmark === l.id ? null : l.id)}
                className={`absolute transform -translate-x-1/2 -translate-y-1/2 rounded-full border-2 p-1 transition-all duration-200 ${
                  activeLandmark === l.id
                    ? `ring-2 ring-${l.color.replace("#", "")} bg-white/[0.15] border-${l.color.replace("#", "")}/80`
                    : `bg-${l.color.replace("#", "")} border-white`
                } left-[${l.cx}%] top-[${l.cy}%]`}
                aria-label={l.label}
                title={l.label}
              >
                <span className="block h-1.5 w-1.5 rounded-full bg-white" />
              </button>
            ))}

            {/* Vascular arcade reference arcs */}
            <svg className="absolute inset-0 pointer-events-none h-full w-full" preserveAspectRatio="none">
              <defs>
                <marker id="arrowhead" markerWidth="10" markerHeight="7" refX="0" refY="3.5" orient="auto">
                  <polygon points="0 0, 10 3.5, 0 7" fill="#34d399" />
                </marker>
              </defs>
              {/* Superior arcade arc */}
              <path
                d="M 60,32 Q 90,25 90,50"
                stroke="#34d399"
                strokeWidth="2"
                fill="none"
                strokeDasharray="6,4"
                opacity={0.6}
              />
              {/* Inferior arcade arc */}
              <path
                d="M 60,68 Q 90,75 90,50"
                stroke="#34d399"
                strokeWidth="2"
                fill="none"
                strokeDasharray="6,4"
                opacity={0.6}
              />
              {/* Vessel lines */}
              <path
                d="M 78,50 L 90,50"
                stroke="#34d399"
                strokeWidth="1.5"
                fill="none"
                strokeDasharray="4,4"
                opacity={0.5}
                markerEnd="url(#arrowhead)"
              />
            </svg>

            <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,transparent_55%,rgba(0,0,0,0.45)_100%)]" />
            <div className="absolute left-3 top-3 flex gap-1.5">
              <span className="inline-flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-slate-300 backdrop-blur">
                <ScanEye size={11} /> {t.anatomy.original}
              </span>
              <span className="inline-flex items-center gap-1 rounded-md bg-[#264b79]/30 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-[#9ec1ea] backdrop-blur">
                <Layers size={11} /> {t.anatomy.reference}
              </span>
            </div>
          </>
        )}

        {!overlayEnabled && (
          <div className="absolute inset-x-0 bottom-0 bg-black/70 px-3 py-2 text-[11px] leading-snug text-amber-200/90">
            Anatomy overlay hidden
          </div>
        )}
      </div>

      {/* Landmark detail panel */}
      {landmark && (
        <div className="rounded-xl border border-[#264b79]/30 bg-[#264b79]/10 p-3 text-[11px]">
          <div className="flex items-start gap-2">
            <span className="mt-0.5 shrink-0 w-2 h-2 rounded-full" style={{ backgroundColor: landmark.color }} />
            <div>
              <p className="text-sm font-semibold text-white">{landmark.label}</p>
              <p className="text-xs text-slate-400">{landmark.description}</p>
            </div>
          </div>
          <p className="mt-1 text-[10px] text-slate-500">
            {t.anatomy.notDiagnosis}
          </p>
        </div>
      )}

      {/* Disclaimer */}
      <p className="text-[10px] text-slate-500 leading-relaxed">
        <ShieldAlert size={11} className="mt-0.5 shrink-0 text-slate-500" />
        {" "}
        Anatomical CV analysis is a visual reference only. Landmark positions are
        approximate and are not derived from the AI model or Grad-CAM. Always rely
        on a qualified eye care professional for clinical interpretation.
      </p>
    </div>
  );
};

export default AnatomicalAnalysis;
