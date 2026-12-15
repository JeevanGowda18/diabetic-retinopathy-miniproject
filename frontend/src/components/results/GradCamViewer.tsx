import React, { useState } from "react";
import { Layers, ScanEye } from "lucide-react";
import { AuthedImage } from "@/components/ui/AuthedImage";

export const GradCamViewer: React.FC<{
  imageUrl: string | null;
  gradcamUrl: string | null;
  alt: string;
  opacityLabel: string;
  originalLabel: string;
  heatmapLabel: string;
  unavailableText: string;
}> = ({ imageUrl, gradcamUrl, alt, opacityLabel, originalLabel, heatmapLabel, unavailableText }) => {
  const [opacity, setOpacity] = useState(0.65);

  return (
    <div>
      <div className="relative mx-auto aspect-square w-full max-w-[420px] overflow-hidden rounded-2xl border border-white/10 bg-[#05070f]">
        <AuthedImage path={imageUrl} alt={alt} className="absolute inset-0 h-full w-full object-cover" fallbackText={unavailableText} />
        {gradcamUrl ? (
          <div className="absolute inset-0" style={{ opacity }}>
            <AuthedImage path={gradcamUrl} alt={`${alt} Grad-CAM`} className="h-full w-full object-cover" fallbackText={unavailableText} />
          </div>
        ) : (
          <div className="absolute inset-x-0 bottom-0 bg-black/70 px-3 py-2 text-[11px] leading-snug text-amber-200/90">{unavailableText}</div>
        )}

        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,transparent_55%,rgba(0,0,0,0.45)_100%)]" />
        <div className="absolute left-3 top-3 flex gap-1.5">
          <span className="inline-flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-slate-300 backdrop-blur">
            <ScanEye size={11} /> {originalLabel}
          </span>
          {gradcamUrl && (
            <span className="inline-flex items-center gap-1 rounded-md bg-[#8a5cf0]/30 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-violet-200 backdrop-blur">
              <Layers size={11} /> {heatmapLabel}
            </span>
          )}
        </div>
      </div>

      {gradcamUrl && (
        <div className="mt-4">
          <div className="mb-1.5 flex items-center justify-between text-[11px] text-slate-500">
            <span>{opacityLabel}</span>
            <span className="font-mono text-slate-300">{Math.round(opacity * 100)}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={100}
            value={Math.round(opacity * 100)}
            onChange={(e) => setOpacity(Number(e.target.value) / 100)}
            className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-white/10 accent-[#38d5f5]"
            aria-label={opacityLabel}
          />
        </div>
      )}
    </div>
  );
};

export default GradCamViewer;
