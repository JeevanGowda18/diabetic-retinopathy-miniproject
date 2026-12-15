import React, { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, Globe, RefreshCw, CheckCircle2, AlertTriangle, UserPlus, Brain, Stethoscope } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useToast } from "@/components/ui/Toast";
import { PageHeader } from "@/components/ui/PageHeader";
import { useBackendStatus } from "@/hooks/useBackendStatus";
import { LANGUAGES } from "@/i18n/translations";
import type { Language } from "@/types/languages";

const LANG_ICONS: Record<string, string> = {
  en: "🇬🇧", hi: "🇮🇳", bn: "🇮🇳", te: "🇮🇳", mr: "🇮🇳", ta: "🇮🇳",
  gu: "🇮🇳", kn: "🇮🇳", ml: "🇮🇳", or: "🇮🇳", pa: "🇮🇳", as: "🇮🇳",
  ur: "🇵🇰", sa: "🇮🇳", kok: "🇮🇳", mni: "🇮🇳", sd: "🇵🇰", doi: "🇮🇳",
  ks: "🇮🇳", ne: "🇳🇵", sat: "🇮🇳", ma: "🇮🇳", br: "🇮🇳",
};

export default function LanguageTestPage() {
  const { t, language, setLanguage, allLanguages: allLangs, translationsLoaded, translationsLoading } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const { isHealthy: backendHealthy } = useBackendStatus({ enabled: true, initialCheck: true });

  const [testSection, setTestSection] = useState<"ui" | "patient" | "screening" | "result" | "doctor">("ui");
  const [patientName, setPatientName] = useState("");
  const [patientEmail, setPatientEmail] = useState("");

  const navigateBack = () => navigate("/dashboard");

  return (
    <div className="relative flex min-h-screen bg-[#0b1020]">
      <PageHeader
        title="Language Test"
        subtitle="Verify all 22 Indian languages across the application"
        icon={<Globe size={22} />}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<ArrowLeft size={15} />} onClick={navigateBack}>
              Back to Dashboard
            </Button>
          </>
        }
      />

      {backendHealthy === false && (
        <div className="p-4 mx-4 rounded-xl border border-rose-500/30 bg-rose-500/10">
          <div className="flex items-start gap-2">
            <AlertTriangle size={16} className="text-rose-400 shrink-0 mt-0.5" />
            <span className="text-sm text-rose-200">
              Backend not available. Language packs load from backend API.
            </span>
          </div>
        </div>
      )}

      <div className="flex flex-1 items-center justify-center px-4 pb-10">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-5xl"
        >
          <div className="drv-panel rounded-2xl p-7 sm:p-8">

            <div className="mb-8 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Globe size={20} className="text-[#38d5f5]" />
                <h2 className="text-xl font-bold tracking-tight text-white">
                  {t.common.language} / {t.common.poweredBy.split(" ")[0]}
                </h2>
              </div>
              <div className="flex gap-1">
                {allLangs.map((lang) => (
                  <Button
                    key={lang.code}
                    size="sm"
                    variant={language === lang.code ? "secondary" : "outline"}
                    onClick={() => setLanguage(lang.code as Language)}
                    className="text-xs px-3 py-1.5"
                  >
                    {LANG_ICONS[lang.code] || "🌐"} {lang.nativeName}
                  </Button>
                ))}
              </div>
            </div>

            <div className="flex gap-4 mb-6">
              <Badge
                variant={translationsLoaded ? "success" : translationsLoading ? "info" : "warning"}
                className="flex items-center gap-2 text-xs"
              >
                {translationsLoaded ? <CheckCircle2 size={14} className="mr-1" /> : <RefreshCw size={14} className={`mr-1 ${translationsLoading ? "animate-pulse" : ""}`} />}
                Translations: {translationsLoaded ? "Loaded" : translationsLoading ? "Loading…" : "Pending"}
              </Badge>
              <Badge
                variant={backendHealthy === false ? "danger" : "neutral"}
                className="flex items-center gap-2 text-xs"
              >
                {backendHealthy === false ? "Offline" : "Online"}
              </Badge>
            </div>

            <div className="space-y-6">
              <div className="flex gap-2">
                {[
                  { id: "ui", label: "UI Translation" },
                  { id: "patient", label: "Patient Registration" },
                  { id: "screening", label: "Screening Instructions" },
                  { id: "result", label: "AI Result Explanation" },
                  { id: "doctor", label: "Doctor Referral" },
                ].map((section) => (
                  <Button
                    key={section.id}
                    size="sm"
                    variant={testSection === section.id ? "secondary" : "outline"}
                    onClick={() => setTestSection(section.id as "ui" | "patient" | "screening" | "result" | "doctor")}
                    className="text-xs font-medium"
                  >
                    {section.label}
                  </Button>
                ))}
              </div>

              {testSection === "ui" && (
                <Card className="p-6 border-blue-500/20 bg-blue-500/5">
                  <CardHeader title="UI Translation Test" icon={<Globe size={18} className="text-blue-400" />} />
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {[
                      t.common.dashboard,
                      t.common.patients,
                      t.common.screenings,
                      t.common.reports,
                      t.common.admin,
                      t.common.help,
                      t.common.logout,
                      t.common.save,
                      t.common.cancel,
                      t.common.confirm,
                      t.common.download,
                      t.common.email,
                      t.common.generate,
                      t.common.print,
                      t.common.language,
                    ].map((text, i) => (
                      <div key={i} className="p-3 rounded-xl border border-white/5 bg-white/[0.02] text-sm text-slate-300">
                        {text}
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              {testSection === "patient" && (
                <Card className="p-6 border-emerald-500/20 bg-emerald-500/5">
                  <CardHeader title={t.patients.registerTitle} icon={<UserPlus size={18} className="text-emerald-400" />} />
                  <p className="text-sm text-slate-400 mb-4">{t.patients.registerSubtitle}</p>
                  <form className="space-y-4">
                    <div className="grid sm:grid-cols-2 gap-4">
                      <Input
                        label={t.patients.name}
                        placeholder={t.patients.namePlaceholder}
                        value={patientName}
                        onChange={(e) => setPatientName(e.target.value)}
                      />
                      <Input
                        label={t.patients.emailLabelSignup}
                        placeholder={t.patients.emailPlaceholderSignup}
                        value={patientEmail}
                        onChange={(e) => setPatientEmail(e.target.value)}
                      />
                    </div>
                    <Button type="button" disabled={!patientName || !patientEmail} onClick={() => toast.success(t.patients.created)}>
                      {t.patients.register}
                    </Button>
                  </form>
                </Card>
              )}

              {testSection === "screening" && (
                <Card className="p-6 border-purple-500/20 bg-purple-500/5">
                  <CardHeader title={t.screening.title} icon={<Brain size={18} className="text-purple-400" />} />
                  <p className="text-sm text-slate-400 mb-4">{t.screening.subtitle}</p>
                  <div className="space-y-3">
                    {[t.screening.tip1, t.screening.tip2, t.screening.tip3, t.screening.tip4].map((tip, i) => (
                      <div key={i} className="flex items-start gap-2 p-3 rounded-xl border border-white/5 bg-white/[0.02]">
                        <span className="text-purple-400 shrink-0 mt-0.5">{i + 1}</span>
                        <p className="text-sm text-slate-300">{tip}</p>
                      </div>
                    ))}
                  </div>
                  <p className="mt-4 text-xs text-slate-500">{t.screening.secureNote}</p>
                </Card>
              )}

              {testSection === "result" && (
                <Card className="p-6 border-amber-500/20 bg-amber-500/5">
                  <CardHeader title={t.results.title} icon={<Brain size={18} className="text-amber-400" />} />
                  <div className="space-y-4">
                    <div className="flex items-center gap-3">
                      <Badge variant="info" className="text-xs font-medium">AI Prediction</Badge>
                      <span className="text-lg font-bold text-slate-200">Mild NPDR</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <Badge variant="warning" className="text-xs font-medium">Confidence</Badge>
                      <span className="text-lg font-bold text-slate-200">87.5%</span>
                    </div>
                    <div className="p-4 rounded-xl border border-amber-100 bg-amber-5">
                      <p className="text-sm text-amber-800">{t.results.aiPredictionMeaning}</p>
                    </div>
                    <div className="flex gap-4 mt-4">
                      <Button variant="outline" size="sm">{t.results.explainToPatient}</Button>
                      <Button variant="outline" size="sm">{t.results.generatePDF}</Button>
                    </div>
                  </div>
                </Card>
              )}

              {testSection === "doctor" && (
                <Card className="p-6 border-rose-500/20 bg-rose-500/5">
                  <CardHeader title={t.doctor.referralTitle} icon={<Stethoscope size={18} className="text-rose-400" />} />
                  <p className="text-sm text-slate-400 mb-4">{t.doctor.referralSubtitle}</p>
                  <div className="p-4 rounded-xl border border-rose-100 bg-rose-5">
                    <p className="text-sm text-rose-800">{t.doctor.referralMessage}</p>
                    <div className="mt-4 flex gap-3">
                      <Button variant="outline" size="sm">{t.doctor.viewDoctor}</Button>
                      <Button variant="outline" size="sm">{t.doctor.scheduleFollowUp}</Button>
                    </div>
                  </div>
                  <p className="mt-4 text-xs text-rose-500/70">
                    ⚠ {t.doctor.notADiagnosis}
                  </p>
                </Card>
              )}
            </div>

            <div className="mt-8 pt-8 border-t border-white/10">
              <p className="text-[11px] text-slate-500">
                Testing language: <span className="font-bold text-slate-200 capitalize">{language}</span> ({allLangs.find((l) => l.code === language)?.english})
              </p>
              <p className="text-[11px] text-slate-500">
                All translations load from backend API at /api/languages/{language}/ui
              </p>
            </div>

          </div>
        </motion.div>
      </div>
    </div>
  );
}
