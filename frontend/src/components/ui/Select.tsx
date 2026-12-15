import React from "react";

type SelectProps = React.SelectHTMLAttributes<HTMLSelectElement> & {
  label?: string;
  error?: string;
  helper?: string;
};

export const Select: React.FC<SelectProps> = ({ label, error, helper, className = "", children, ...rest }) => (
  <div className="w-full">
    {label && <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">{label}</label>}
    <select
      className={`w-full appearance-none rounded-xl border bg-[#0f1a2e] px-4 py-2.5 text-sm text-slate-100 outline-none transition-all ${
        error ? "border-rose-500/60" : "border-white/10 hover:border-white/20 focus:border-[#4f8cdb]/70"
      } ${className}`}
      {...rest}
    >
      {children}
    </select>
    {error ? (
      <p className="mt-1.5 text-xs text-rose-300" role="alert">{error}</p>
    ) : (
      helper && <p className="mt-1.5 text-xs text-slate-500">{helper}</p>
    )}
  </div>
);

export default Select;
