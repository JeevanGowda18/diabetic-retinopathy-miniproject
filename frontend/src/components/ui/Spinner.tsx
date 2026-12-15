import React from "react";

export const Spinner: React.FC<{ size?: number; text?: string; className?: string }> = ({ size = 22, text, className = "" }) => (
  <div className={`inline-flex flex-col items-center justify-center gap-3 ${className}`} role="status" aria-live="polite">
    <span
      className="inline-block animate-spin rounded-full border-2 border-[#4f8cdb]/25 border-t-[#38d5f5]"
      style={{ width: size, height: size }}
      aria-hidden
    />
    {text && <span className="text-sm text-slate-400">{text}</span>}
  </div>
);

export const PageLoader: React.FC<{ text?: string }> = ({ text }) => (
  <div className="flex min-h-[45vh] items-center justify-center">
    <Spinner size={34} text={text} />
  </div>
);

export default Spinner;
