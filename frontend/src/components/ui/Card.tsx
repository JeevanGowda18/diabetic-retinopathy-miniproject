import React from "react";

export const Card: React.FC<React.HTMLAttributes<HTMLDivElement> & { glow?: boolean; pad?: string }> = ({
  glow = false,
  pad = "p-6",
  className = "",
  children,
  ...rest
}) => (
  <div className={`drv-panel rounded-2xl ${pad} ${glow ? "drv-shadow-glow" : ""} ${className}`} {...rest}>
    {children}
  </div>
);

export const CardHeader: React.FC<{
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
}> = ({ title, subtitle, icon, action }) => (
  <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
    <div className="flex items-center gap-3">
      {icon && <span className="rounded-xl border border-white/10 bg-white/[0.04] p-2 text-[#7ab4f4]">{icon}</span>}
      <div>
        <h3 className="text-base font-semibold tracking-tight text-white">{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
      </div>
    </div>
    {action}
  </div>
);

export default Card;
