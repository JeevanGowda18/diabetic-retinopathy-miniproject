import React from "react";
import { motion } from "framer-motion";

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
}> = ({ title, subtitle, icon, actions }) => (
  <motion.div
    initial={{ opacity: 0, y: -6 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.35 }}
    className="mb-6 flex flex-wrap items-start justify-between gap-4"
  >
    <div className="flex items-start gap-3">
      {icon && (
        <span className="mt-0.5 rounded-xl border border-white/10 bg-white/[0.04] p-2.5 text-[#38d5f5]">{icon}</span>
      )}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-[28px]">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-slate-400">{subtitle}</p>}
      </div>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
  </motion.div>
);

export default PageHeader;
