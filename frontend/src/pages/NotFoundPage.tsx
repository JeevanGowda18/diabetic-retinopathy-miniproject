import React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Compass } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { Logo } from "@/components/brand/Logo";

export default function NotFoundPage() {
  const { t } = useI18n();

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-[#0b1020] px-4 text-center">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute inset-0 drv-bg-grid opacity-50" />
        <div className="absolute left-1/2 top-1/3 h-[420px] w-[420px] -translate-x-1/2 rounded-full bg-[#264b79]/20 blur-[120px]" />
      </div>

      <div className="relative z-10">
        <Logo size={44} withText={false} className="justify-center" />
        <p className="mt-6 text-7xl font-black tracking-tighter text-white/10 sm:text-8xl">404</p>
        <div className="-mt-10 flex flex-col items-center">
          <span className="rounded-2xl border border-white/10 bg-white/[0.04] p-3 text-[#38d5f5]">
            <Compass size={26} />
          </span>
          <h1 className="mt-3 text-2xl font-bold tracking-tight text-white">{t.errors.notFound}</h1>
          <p className="mt-2 max-w-sm text-sm text-slate-400">{t.common.somethingWrong}</p>
          <Link
            to="/dashboard"
            className="mt-6 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#264b79] via-[#4f8cdb] to-[#38d5f5] px-5 py-2.5 text-sm font-semibold text-white shadow-[0_6px_24px_rgba(79,140,219,0.35)] transition hover:brightness-110"
          >
            <ArrowLeft size={16} /> {t.common.backToDashboard}
          </Link>
        </div>
      </div>
    </div>
  );
}
