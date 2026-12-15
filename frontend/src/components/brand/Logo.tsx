import React from "react";

export const Logo: React.FC<{ size?: number; withText?: boolean; className?: string }> = ({
  size = 36,
  withText = true,
  className = "",
}) => (
  <div className={`flex items-center gap-2.5 ${className}`}>
    <span className="relative inline-flex" style={{ width: size, height: size }}>
      <svg viewBox="0 0 48 48" width={size} height={size} fill="none" aria-hidden>
        <defs>
          <linearGradient id="drvLogoGrad" x1="4" y1="6" x2="44" y2="42" gradientUnits="userSpaceOnUse">
            <stop stopColor="#38d5f5" />
            <stop offset="0.55" stopColor="#4f8cdb" />
            <stop offset="1" stopColor="#8a5cf0" />
          </linearGradient>
          <radialGradient id="drvLogoCore" cx="0.5" cy="0.5" r="0.5">
            <stop stopColor="#0b1020" />
            <stop offset="0.7" stopColor="#142238" />
            <stop offset="1" stopColor="#264b79" />
          </radialGradient>
        </defs>
        <path
          d="M3.5 24C7.8 15.6 15.2 10 24 10s16.2 5.6 20.5 14c-4.3 8.4-11.7 14-20.5 14S7.8 32.4 3.5 24Z"
          stroke="url(#drvLogoGrad)"
          strokeWidth="2.4"
          strokeLinejoin="round"
        />
        <circle cx="24" cy="24" r="8.2" fill="url(#drvLogoCore)" stroke="url(#drvLogoGrad)" strokeWidth="2" />
        <circle cx="24" cy="24" r="3.4" fill="#38d5f5" />
        <circle cx="21.4" cy="21.4" r="1.15" fill="#ffffff" opacity="0.9" />
        <path d="M10 12.5 13.5 16M38 12.5 34.5 16" stroke="#38d5f5" strokeWidth="1.6" strokeLinecap="round" opacity="0.7" />
      </svg>
      <span className="absolute inset-0 -z-10 rounded-full bg-[#38d5f5]/20 blur-lg" />
    </span>
    {withText && (
      <span className="leading-none">
        <span className="block text-[15px] font-bold tracking-tight text-white">
          DR <span className="text-[#38d5f5]">Vision</span> AI
        </span>
        <span className="mt-1 block text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">Retinal screening</span>
      </span>
    )}
  </div>
);

export default Logo;
