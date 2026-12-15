import React from "react";

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline" | "subtle";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
  icon?: React.ReactNode;
  fullWidth?: boolean;
};

const SIZES: Record<string, string> = {
  sm: "px-3.5 py-1.5 text-xs",
  md: "px-5 py-2.5 text-sm",
  lg: "px-7 py-3 text-base",
};

const VARIANTS: Record<string, string> = {
  primary:
    "bg-gradient-to-r from-[#264b79] via-[#4f8cdb] to-[#38d5f5] text-white shadow-[0_6px_24px_rgba(79,140,219,0.35)] hover:brightness-110 hover:shadow-[0_8px_30px_rgba(56,213,245,0.35)] active:scale-[0.98]",
  secondary:
    "bg-white/[0.06] text-slate-100 border border-white/10 hover:bg-white/[0.12] hover:border-white/20",
  ghost: "bg-transparent text-slate-300 hover:bg-white/[0.06] hover:text-white",
  danger: "bg-rose-600/90 text-white hover:bg-rose-600 shadow-lg shadow-rose-950/40 active:scale-[0.98]",
  outline:
    "bg-transparent text-[#7ab4f4] border border-[#4f8cdb]/40 hover:bg-[#264b79]/25 hover:border-[#4f8cdb]/70",
  subtle: "bg-[#264b79]/25 text-[#9ec1ea] border border-[#4f8cdb]/20 hover:bg-[#264b79]/40",
};

export const Button: React.FC<ButtonProps> = ({
  variant = "primary",
  size = "md",
  loading = false,
  icon,
  fullWidth = false,
  disabled,
  children,
  className = "",
  type = "button",
  ...rest
}) => (
  <button
    type={type}
    disabled={disabled || loading}
    className={`inline-flex items-center justify-center gap-2 font-semibold rounded-xl transition-all duration-200 outline-none focus-visible:ring-2 focus-visible:ring-[#38d5f5]/60 focus-visible:ring-offset-2 focus-visible:ring-offset-[#0b1020] disabled:opacity-45 disabled:cursor-not-allowed disabled:hover:brightness-100 ${SIZES[size]} ${VARIANTS[variant]} ${fullWidth ? "w-full" : ""} ${className}`}
    {...rest}
  >
    {loading ? (
      <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />
    ) : (
      icon
    )}
    {children}
  </button>
);

export default Button;
