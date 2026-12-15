import React, { useId } from "react";

type InputProps = React.InputHTMLAttributes<HTMLInputElement> & {
  label?: string;
  helper?: string;
  error?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
};

export const Input: React.FC<InputProps> = ({
  label,
  helper,
  error,
  leftIcon,
  rightIcon,
  id,
  className = "",
  ...rest
}) => {
  const genId = useId();
  const inputId = id || genId;
  return (
    <div className="w-full">
      {label && (
        <label htmlFor={inputId} className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">
          {label}
        </label>
      )}
      <div className="relative">
        {leftIcon && (
          <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-500">{leftIcon}</span>
        )}
        <input
          id={inputId}
          className={`w-full rounded-xl border bg-white/[0.04] px-4 py-2.5 text-sm text-slate-100 outline-none transition-all placeholder:text-slate-600 ${
            error
              ? "border-rose-500/60 focus:border-rose-400"
              : "border-white/10 hover:border-white/20 focus:border-[#4f8cdb]/70 focus:bg-white/[0.06]"
          } ${leftIcon ? "pl-10" : ""} ${rightIcon ? "pr-10" : ""} ${className}`}
          {...rest}
        />
        {rightIcon && <span className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500">{rightIcon}</span>}
      </div>
      {error ? (
        <p className="mt-1.5 text-xs text-rose-300" role="alert">
          {error}
        </p>
      ) : (
        helper && <p className="mt-1.5 text-xs text-slate-500">{helper}</p>
      )}
    </div>
  );
};

export default Input;
