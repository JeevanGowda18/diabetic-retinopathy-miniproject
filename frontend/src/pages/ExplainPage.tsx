import React, { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Languages, Printer, ShieldCheck, Sparkles, Stethoscope } from "lucide-react";
import { useI18n, useClassDescriptions, useClassLabels } from "@/i18n/I18nProvider";
import { T } from "@/i18n/translations";
import type { Language } from "@/types/languages";
import { usePatient, usePrediction, useScreening } from "@/hooks/useApi";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { PageLoader } from "@/components/ui/Spinner";
import { formatDate } from "@/utils/format";

const LANGS: { code: Language; label: string }[] = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी" },
  { code: "kn", label: "ಕನ್ನಡ" },
];

const pick = (node: Record<string, string>, lang: string) => node[lang] ?? node.en;

export default function ExplainPage() {
  const { id } = useParams();
  const screeningId = Number(id);
  const { t } = useI18n();
  const labels = useClassLabels();
  const descriptions = useClassDescriptions();
  const navigate = useNavigate();

  const { data: screening, isLoading } = useScreening(screeningId);
  const { data: prediction } = usePrediction(screeningId);
  const { data: patient } = usePatient(screening?.patientId);
  const [scriptLang, setScriptLang] = useState<Language>("en");
  const [understood, setUnderstood] = useState<"yes" | "no" | null>(null);

  if (isLoading) return <PageLoader text={t.common.loading} />;
  if (!screening) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" icon={<ArrowLeft size={16} />} onClick={() => navigate("/screenings")}>{t.results.backToScreenings}</Button>
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">{t.explain.noResult}</div>
      </div>
    );
  }

  const pred = prediction ?? screening.prediction ?? null;
  const cls = pred?.predictedClass ?? 0;
  const classLabel = pick((T.classes.names as any)[`c${cls}`], scriptLang);
  const classDesc = pick((T.classes.desc as any)[`c${cls}`], scriptLang);
  const script = pick((T.help.cards[7].text as any), scriptLang);
  const nextStep = pick(T.explain.nextSteps, scriptLang);

  return (
    <div>
      <div className="no-print mb-4">
        <button
          onClick={() => navigate(`/screenings/${screening.id}`)}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white"
        >
          <ArrowLeft size={14} /> {t.explain.backToResult}
        </button>
      </div>

      <div className="no-print">
        <PageHeader
          title={t.explain.title}
          subtitle={t.explain.subtitle}
          icon={<Languages size={22} />}
          actions={
            <>
              <Button variant="secondary" size="sm" icon={<Printer size={15} />} onClick={() => window.print()}>
                {t.explain.print}
              </Button>
              <Button size="sm" icon={<Stethoscope size={15} />} onClick={() => navigate(`/screenings/${screening.id}`)}>
                {t.explain.backToResult}
              </Button>
            </>
          }
        />
      </div>

      <div className="print-area space-y-4">
        {/* Language tabs */}
        <div className="no-print flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t.explain.selectLanguage}:</span>
          {LANGS.map((l) => (
            <button
              key={l.code}
              onClick={() => setScriptLang(l.code)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                scriptLang === l.code
                  ? "border-[#38d5f5]/50 bg-[#38d5f5]/10 text-[#8fe7f8]"
                  : "border-white/10 bg-white/[0.03] text-slate-400 hover:text-white"
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>

        <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
          <Card className="print-block">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="rounded-lg bg-[#264b79]/35 p-2 text-[#7ab4f4]"><Sparkles size={17} /></span>
                <h3 className="text-base font-semibold text-white">{t.explain.patientScriptTitle}</h3>
              </div>
              <Badge variant={cls === 0 ? "success" : cls >= 3 ? "danger" : "warning"}>{classLabel}</Badge>
            </div>

            <div className="rounded-2xl border border-white/[0.07] bg-white/[0.02] p-5">
              <p className="text-[15px] leading-relaxed text-slate-200">{script}</p>
              <p className="mt-4 text-[15px] font-semibold leading-relaxed text-white">{classDesc}</p>
              <p className="mt-4 text-[15px] leading-relaxed text-slate-200">{nextStep}</p>
            </div>

            <div className="mt-5 grid gap-2 sm:grid-cols-2">
              <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{t.common.patient}</p>
                <p className="mt-0.5 text-sm font-semibold text-white">{patient?.name ?? screening.patientName ?? "—"}</p>
                <p className="text-[11px] text-slate-500">{patient?.patientId ?? screening.patientCode}</p>
              </div>
              <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{t.results.screeningInfo}</p>
                <p className="mt-0.5 font-mono text-xs text-white">{screening.screeningId}</p>
                <p className="text-[11px] text-slate-500">{formatDate(screening.screeningDate)}</p>
              </div>
            </div>
          </Card>

          <div className="space-y-4">
            <Card className="print-block">
              <CardHeader title={t.explain.whatThisMeans} icon={<Stethoscope size={18} />} />
              <p className="text-sm font-semibold text-white">{classLabel}</p>
              <p className="mt-1.5 text-[12.5px] leading-relaxed text-slate-400">{classDesc}</p>
              <div className="mt-4 flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5 text-xs">
                <span className="text-slate-500">{t.results.aiPrediction}</span>
                <span className="font-semibold text-slate-200">{pred ? labels[cls] : t.common.notAvailable}</span>
              </div>
              <div className="mt-2 flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5 text-xs">
                <span className="text-slate-500">{t.results.confidence}</span>
                <span className="font-mono font-semibold text-slate-200">{pred ? `${(pred.confidence * 100).toFixed(1)}%` : "—"}</span>
              </div>
            </Card>

            <Card className="print-block">
              <CardHeader title={t.explain.gradcamTitle} icon={<Sparkles size={18} />} />
              <p className="text-[12.5px] leading-relaxed text-slate-400">{pick(T.explain.gradcamText, scriptLang)}</p>
            </Card>
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="print-block">
            <CardHeader title={t.explain.safetyTitle} icon={<ShieldCheck size={18} />} />
            <ul className="space-y-2.5">
              {[T.explain.safety1, T.explain.safety2, T.explain.safety3, T.explain.safety4].map((line, i) => (
                <li key={i} className="flex items-start gap-2.5 text-[12.5px] leading-relaxed text-slate-400">
                  <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                  {pick(line, scriptLang)}
                </li>
              ))}
            </ul>
            <p className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/[0.05] px-3 py-2 text-[11px] leading-relaxed text-amber-200/80">
              {t.explain.staffReminder}
            </p>
          </Card>

          <Card className="no-print">
            <CardHeader title={t.explain.teachBackTitle} icon={<CheckCircle2 size={18} />} />
            <p className="text-[12.5px] leading-relaxed text-slate-400">{t.explain.teachBackText}</p>
            <div className="mt-4 grid gap-2 sm:grid-cols-2">
              <button
                onClick={() => setUnderstood("yes")}
                className={`flex items-center gap-2 rounded-xl border px-3.5 py-3 text-left text-xs font-medium transition ${
                  understood === "yes"
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                    : "border-white/10 bg-white/[0.02] text-slate-400 hover:border-white/20"
                }`}
              >
                <CheckCircle2 size={16} /> {t.explain.understands}
              </button>
              <button
                onClick={() => setUnderstood("no")}
                className={`flex items-center gap-2 rounded-xl border px-3.5 py-3 text-left text-xs font-medium transition ${
                  understood === "no"
                    ? "border-amber-500/40 bg-amber-500/10 text-amber-200"
                    : "border-white/10 bg-white/[0.02] text-slate-400 hover:border-white/20"
                }`}
              >
                <Stethoscope size={16} /> {t.explain.notUnderstands}
              </button>
            </div>
            {understood === "no" && (
              <p className="mt-3 rounded-lg border border-amber-500/20 bg-amber-500/[0.05] px-3 py-2 text-[11px] leading-relaxed text-amber-200/80">
                {t.explain.teachBackText}
              </p>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
