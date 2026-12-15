import React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowRight,
  Brain,
  CheckCircle2,
  Eye,
  FileText,
  Languages,
  Lock,
  ScanEye,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  Users,
} from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { Logo } from "@/components/brand/Logo";

const fade = (delay = 0) => ({
  initial: { opacity: 0, y: 18 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: "-60px" },
  transition: { duration: 0.55, delay, ease: [0.22, 1, 0.36, 1] as const },
});

const RetinaVisual: React.FC = () => (
  <div className="relative mx-auto aspect-square w-full max-w-[440px]">
    <div className="absolute inset-0 rounded-full bg-[#38d5f5]/10 blur-[70px]" />
    <div className="absolute inset-6 rounded-full border border-[#4f8cdb]/20" />
    <div className="absolute inset-12 rounded-full border border-dashed border-[#4f8cdb]/15 drv-spin-slow" />
    <div className="absolute inset-[72px] rounded-full border border-[#38d5f5]/10" />

    <div className="drv-retina-frame absolute inset-[86px] border border-[#4f8cdb]/30 bg-[radial-gradient(circle_at_45%_40%,#7a3b1c_0%,#4a1f12_38%,#220d09_72%,#0b1020_100%)] shadow-[inset_0_0_60px_rgba(0,0,0,0.85),0_0_60px_rgba(56,213,245,0.12)]">
      {/* Stylised retinal vessels (decorative, not a patient image) */}
      <svg viewBox="0 0 200 200" className="absolute inset-0 h-full w-full opacity-60" aria-hidden>
        <defs>
          <linearGradient id="vessel" x1="0" y1="0" x2="1" y2="1">
            <stop stopColor="#f59e0b" />
            <stop offset="1" stopColor="#b45309" />
          </linearGradient>
        </defs>
        <g fill="none" stroke="url(#vessel)" strokeLinecap="round">
          <path d="M100 100 C80 80 60 70 40 62" strokeWidth="3.4" />
          <path d="M40 62 C32 58 26 52 22 44" strokeWidth="2.1" />
          <path d="M100 100 C118 78 136 64 156 56" strokeWidth="3.1" />
          <path d="M156 56 C164 52 170 46 174 38" strokeWidth="1.8" />
          <path d="M100 100 C92 120 80 138 64 150" strokeWidth="2.7" />
          <path d="M64 150 C56 156 48 160 40 162" strokeWidth="1.6" />
          <path d="M100 100 C112 122 124 140 140 152" strokeWidth="2.4" />
          <path d="M140 152 C148 158 154 162 162 164" strokeWidth="1.5" />
          <path d="M100 100 C100 82 100 66 100 48" strokeWidth="2.2" />
        </g>
        <circle cx="100" cy="100" r="15" fill="#fbbf24" opacity="0.22" />
        <circle cx="100" cy="100" r="6" fill="#fde68a" opacity="0.75" />
        <circle cx="64" cy="76" r="2.4" fill="#fca5a5" opacity="0.7" />
        <circle cx="138" cy="128" r="2" fill="#fca5a5" opacity="0.6" />
        <circle cx="120" cy="70" r="1.7" fill="#fde68a" opacity="0.6" />
      </svg>

      <div className="drv-scanline" />
      <div className="absolute inset-0 rounded-full drv-ring-pulse border-2 border-[#38d5f5]/40" />
      <div className="absolute inset-0 rounded-full bg-[radial-gradient(circle_at_30%_25%,rgba(255,255,255,0.16),transparent_45%)]" />
    </div>

    {/* Orbit nodes */}
    <div className="drv-orbit-dot absolute inset-0">
      <span className="absolute left-1/2 top-2 h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-[#38d5f5] shadow-[0_0_12px_#38d5f5]" />
    </div>
    <div className="absolute right-1 top-1/4 rounded-xl border border-white/10 bg-[#0f1a2e]/90 px-3 py-2 shadow-xl backdrop-blur">
      <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">Grad-CAM</p>
      <p className="text-xs font-bold text-[#38d5f5]">Attention mapped</p>
    </div>
    <div className="absolute -left-2 bottom-1/4 rounded-xl border border-white/10 bg-[#0f1a2e]/90 px-3 py-2 shadow-xl backdrop-blur">
      <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">Model</p>
      <p className="text-xs font-bold text-emerald-300">5-class CNN</p>
    </div>
  </div>
);

export default function LandingPage() {
  const { t } = useI18n();

  const features = [
    { icon: Brain, title: t.landing.feature1Title, text: t.landing.feature1Text, tone: "text-[#38d5f5] bg-[#38d5f5]/10" },
    { icon: ScanEye, title: t.landing.feature2Title, text: t.landing.feature2Text, tone: "text-violet-300 bg-violet-500/10" },
    { icon: Activity, title: t.landing.feature3Title, text: t.landing.feature3Text, tone: "text-emerald-300 bg-emerald-500/10" },
    { icon: Stethoscope, title: t.landing.feature4Title, text: t.landing.feature4Text, tone: "text-[#7ab4f4] bg-[#4f8cdb]/10" },
    { icon: Languages, title: t.landing.feature5Title, text: t.landing.feature5Text, tone: "text-amber-300 bg-amber-500/10" },
    { icon: FileText, title: t.landing.feature6Title, text: t.landing.feature6Text, tone: "text-rose-300 bg-rose-500/10" },
  ];

  const steps = [
    { n: "01", title: t.landing.how1Title, text: t.landing.how1Text, icon: Users },
    { n: "02", title: t.landing.how2Title, text: t.landing.how2Text, icon: Eye },
    { n: "03", title: t.landing.how3Title, text: t.landing.how3Text, icon: Brain },
    { n: "04", title: t.landing.how4Title, text: t.landing.how4Text, icon: ShieldCheck },
  ];

  const stats = [
    { value: "5", label: t.landing.stat2 },
    { value: "Grad-CAM", label: t.landing.feature2Title },
    { value: "3", label: t.landing.stat3 },
    { value: "100%", label: t.landing.stat4 },
  ];

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#0b1020] text-slate-100">
      {/* background */}
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute inset-0 drv-bg-grid opacity-70" />
        <div className="absolute -top-40 left-1/2 h-[520px] w-[820px] -translate-x-1/2 rounded-full bg-[#264b79]/25 blur-[130px]" />
        <div className="absolute -right-32 top-1/3 h-[420px] w-[420px] rounded-full bg-[#8a5cf0]/10 blur-[130px]" />
      </div>

      <header className="relative z-20 mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-5 sm:px-6">
        <Link to="/" aria-label="DR Vision AI home">
          <Logo />
        </Link>
        <nav className="hidden items-center gap-7 text-sm text-slate-400 md:flex">
          <a href="#features" className="transition hover:text-white">{t.landing.featureTitle}</a>
          <a href="#workflow" className="transition hover:text-white">{t.landing.howTitle}</a>
          <a href="#safety" className="transition hover:text-white">{t.landing.disclaimerTitle}</a>
        </nav>
        <div className="flex items-center gap-2.5">
          <LanguageSwitcher />
          <Link
            to="/login"
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#264b79] via-[#4f8cdb] to-[#38d5f5] px-4 py-2 text-sm font-semibold text-white shadow-[0_6px_22px_rgba(79,140,219,0.35)] transition hover:brightness-110"
          >
            <Lock size={14} /> {t.nav.login}
          </Link>
        </div>
      </header>

      {/* Hero */}
      <section className="relative z-10 mx-auto grid max-w-7xl items-center gap-12 px-4 pb-16 pt-10 sm:px-6 lg:grid-cols-2 lg:pb-24 lg:pt-16">
        <div>
          <motion.div {...fade(0)}>
            <span className="inline-flex items-center gap-2 rounded-full border border-[#38d5f5]/25 bg-[#38d5f5]/[0.06] px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#8fe7f8]">
              <Sparkles size={13} /> {t.landing.badge}
            </span>
          </motion.div>
          <motion.h1 {...fade(0.06)} className="mt-5 text-4xl font-bold leading-[1.08] tracking-tight text-white sm:text-5xl lg:text-6xl">
            {t.landing.heroTitle1}
            <br />
            <span className="drv-gradient-text">{t.landing.heroHighlight}</span>
          </motion.h1>
          <motion.p {...fade(0.12)} className="mt-5 max-w-xl text-base leading-relaxed text-slate-400 sm:text-lg">
            {t.landing.heroSub}
          </motion.p>

          <motion.div {...fade(0.18)} className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              to="/login"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#264b79] via-[#4f8cdb] to-[#38d5f5] px-6 py-3 text-sm font-bold text-white shadow-[0_10px_34px_rgba(79,140,219,0.4)] transition hover:brightness-110 active:scale-[0.98]"
            >
              {t.landing.ctaPrimary} <ArrowRight size={17} />
            </Link>
            <a
              href="#workflow"
              className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-5 py-3 text-sm font-semibold text-slate-200 transition hover:bg-white/[0.08]"
            >
              {t.landing.ctaSecondary}
            </a>
          </motion.div>

          <motion.div {...fade(0.24)} className="mt-9 grid max-w-lg grid-cols-2 gap-3 sm:grid-cols-4">
            {stats.map((s) => (
              <div key={s.label} className="rounded-xl border border-white/[0.07] bg-white/[0.025] px-3 py-2.5">
                <p className="text-lg font-bold text-white">{s.value}</p>
                <p className="mt-0.5 text-[10px] leading-tight text-slate-500">{s.label}</p>
              </div>
            ))}
          </motion.div>
        </div>

        <motion.div initial={{ opacity: 0, scale: 0.94 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }} className="relative">
          <RetinaVisual />
        </motion.div>
      </section>

      {/* Features */}
      <section id="features" className="relative z-10 mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">{t.landing.featureTitle}</h2>
          <p className="mt-2 text-sm text-slate-400">{t.landing.featureSub}</p>
        </div>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f, i) => (
            <motion.div
              key={f.title}
              {...fade(i * 0.05)}
              className="group rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5 transition hover:border-[#4f8cdb]/30 hover:bg-white/[0.045]"
            >
              <span className={`inline-flex rounded-xl p-2.5 ${f.tone}`}>
                <f.icon size={20} />
              </span>
              <h3 className="mt-4 text-sm font-semibold text-white">{f.title}</h3>
              <p className="mt-1.5 text-[13px] leading-relaxed text-slate-400">{f.text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Workflow */}
      <section id="workflow" className="relative z-10 border-y border-white/[0.05] bg-white/[0.012] py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-bold tracking-tight text-white sm:text-3xl">{t.landing.howTitle}</h2>
          <div className="mt-10 grid gap-4 md:grid-cols-4">
            {steps.map((s, i) => (
              <motion.div key={s.n} {...fade(i * 0.07)} className="relative rounded-2xl border border-white/[0.07] bg-[#0f1a2e]/60 p-5">
                <div className="flex items-center justify-between">
                  <span className="rounded-lg bg-[#264b79]/30 p-2 text-[#7ab4f4]"><s.icon size={18} /></span>
                  <span className="text-xs font-bold tracking-widest text-slate-600">{s.n}</span>
                </div>
                <h3 className="mt-4 text-sm font-semibold text-white">{s.title}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-slate-400">{s.text}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Safety */}
      <section id="safety" className="relative z-10 mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <motion.div {...fade(0)} className="relative overflow-hidden rounded-3xl border border-[#4f8cdb]/20 bg-gradient-to-br from-[#142238] via-[#101a30] to-[#0b1020] p-7 sm:p-10">
          <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-[#38d5f5]/10 blur-3xl" />
          <div className="relative grid gap-8 lg:grid-cols-[1.2fr_1fr] lg:items-center">
            <div>
              <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
                <ShieldCheck size={13} /> {t.landing.disclaimerTitle}
              </span>
              <h2 className="mt-4 text-2xl font-bold tracking-tight text-white sm:text-3xl">{t.landing.disclaimerTitle}</h2>
              <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-400">{t.landing.disclaimerText}</p>
            </div>
            <div className="space-y-2.5">
              {[t.explain.safety1, t.explain.safety2, t.explain.safety3, t.explain.safety4].map((line) => (
                <div key={line} className="flex items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-2.5">
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-400" />
                  <p className="text-[12.5px] leading-snug text-slate-300">{line}</p>
                </div>
              ))}
            </div>
          </div>
        </motion.div>
      </section>

      {/* CTA */}
      <section className="relative z-10 mx-auto max-w-7xl px-4 pb-20 sm:px-6">
        <div className="relative overflow-hidden rounded-3xl border border-[#38d5f5]/20 bg-gradient-to-r from-[#264b79]/40 via-[#142238] to-[#8a5cf0]/20 px-6 py-12 text-center sm:px-10">
          <div className="absolute inset-0 drv-bg-grid opacity-40" />
          <div className="relative">
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">{t.landing.ctaPrimary}</h2>
            <p className="mx-auto mt-2 max-w-xl text-sm text-slate-400">{t.landing.heroSub}</p>
            <Link
              to="/login"
              className="mt-6 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#4f8cdb] to-[#38d5f5] px-7 py-3 text-sm font-bold text-[#06111f] shadow-[0_10px_34px_rgba(56,213,245,0.3)] transition hover:brightness-110"
            >
              {t.nav.login} <ArrowRight size={17} />
            </Link>
          </div>
        </div>
      </section>

      <footer className="relative z-10 border-t border-white/[0.06]">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-8 sm:flex-row sm:px-6">
          <Logo size={30} />
          <p className="text-center text-xs text-slate-500">{t.landing.footer}</p>
          <p className="text-[11px] text-slate-600">{t.disclaimer.short}</p>
        </div>
      </footer>
    </div>
  );
}
