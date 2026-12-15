import React from "react";

type TextareaProps = React.TextareaHTMLAttributes<HTMLTextAreaElement> & { label?: string; error?: string };

export const Textarea: React.FC<TextareaProps> = ({ label, error, ...rest }) => (
  <div className="w-full">
    {label && <label className="block text-sm font-medium text-slate-300 mb-1.5">{label}</label>}
    <textarea
      className={`w-full rounded-xl bg-white/5 border border-slate-600/30 text-slate-100 placeholder:text-slate-500 px-4 py-3 text-sm outline-none transition-all focus:border-[#4f8cdb]/60 ${error ? "border-rose-500/60" : ""}`}
      {...rest}
    />
    {error && <p className="mt-1 text-xs text-rose-300" role="alert">{error}</p>}
  </div>
);

export default Textarea;
