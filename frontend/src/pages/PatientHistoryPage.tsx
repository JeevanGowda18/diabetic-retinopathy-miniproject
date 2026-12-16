import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  History,
  ImageIcon,
  ScanEye,
  ShieldAlert,
  Stethoscope,
  TrendingDown,
  TrendingUp,
  Minus,
} from "lucide-react";
import { useI18n, useClassLabels } from "@/i18n/I18nProvider";
import { usePatientHistory, type HistoryEntry } from "@/hooks/useApi";
import { apiErrorMessage, downloadFile, openPdf } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { AuthedImage } from "@/components/ui/AuthedImage";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { reviewStatusLabel } from "@/utils/reviewStatus";
import { classTone, formatDate, pct, qualityVariant } from "@/utils/format";

/**
 * Advanced patient screening history.
 *
 * Everything shown here comes from the records that already exist in SQLite:
 * the AI prediction, the doctor's verification (only when a doctor really
 * recorded it) and the PDF reports that were generated. Nothing is invented.
 */
export default function PatientHistoryPage() {
  const { id } = useParams();
  const patientId = Number(id);
  const { t } = useI18n();
  const labels = useClassLabels();
  const navigate = useNavigate();
  const toast = useToast();

  const { data, isLoading, isError, error } = usePatientHistory(patientId);

  const [compareA, setCompareA] = useState<number | null>(null);
  const [compareB, setCompareB] = useState<number | null>(null);
  const [preview, setPreview] = useState<{ url: string; name: string } | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const timeline: HistoryEntry[] = useMemo(() => data?.timeline ?? [], [data]);

  useEffect(() => {
    if (!timeline.length) return;
    setCompareA((current) => {
      if (current && timeline.some((e) => e.id === current)) return current;
      return timeline[0].id;
    });
    setCompareB((current) => {
      if (current && timeline.some((e) => e.id === current)) return current;
      return timeline.length > 1 ? timeline[timeline.length - 1].id : timeline[0].id;
    });
  }, [timeline]);

  if (isLoading) return <PageLoader text={t.common.loading} />;

  if (isError || !data) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" icon={<ArrowLeft size={16} />} onClick={() => navigate("/patients")}>
          {t.nav.patients}
        </Button>
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">
          {apiErrorMessage(error, t.common.somethingWrong)}
        </div>
      </div>
    );
  }

  const { patient, summary } = data;
  const entryA = timeline.find((e) => e.id === compareA) ?? null;
  const entryB = timeline.find((e) => e.id === compareB) ?? null;

  const openReport = async (url: string, name: string) => {
    setPreviewError(null);
    try {
      await openPdf(url);
    } catch (err) {
      setPreviewError(apiErrorMessage(err, t.common.somethingWrong));
      setPreview({ url, name });
    }
  };

  const downloadReport = async (url: string, name: string) => {
    setPreviewError(null);
    try {
      await downloadFile(url, name);
    } catch (err) {
      setPreviewError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const trendIcon =
    summary.aiStageTrend === "worsened" ? <TrendingUp size={14} /> :
    summary.aiStageTrend === "improved" ? <TrendingDown size={14} /> :
    <Minus size={14} />;

  const trendTone =
    summary.aiStageTrend === "worsened" ? "danger" :
    summary.aiStageTrend === "improved" ? "success" :
    summary.aiStageTrend ? "neutral" : "neutral";

  return (
    <div>
      <button
        onClick={() => navigate(`/patients/${patientId}`)}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white"
      >
        <ArrowLeft size={14} /> {t.nav.patients}
      </button>

      <PageHeader
        title={`${patient.name} — ${t.history.title}`}
        subtitle={`${patient.patientId} · ${t.history.subtitle}`}
        icon={<History size={22} />}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<Stethoscope size={15} />} onClick={() => navigate(`/patients/${patientId}`)}>
              {t.history.profile}
            </Button>
            <Button size="sm" icon={<ScanEye size={15} />} onClick={() => navigate(`/screenings/new?patientId=${patientId}`)}>
              {t.patients.newScreening}
            </Button>
          </>
        }
      />

      <div className="mb-4 rounded-2xl border border-[#4f8cdb]/20 bg-[#264b79]/10 px-4 py-3 text-xs text-slate-300">
        {t.history.disclaimer}
      </div>

      {/* Summary */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard label={t.history.totalScreenings} value={summary.totalScreenings} icon={<ScanEye size={16} />} />
        <StatCard label={t.history.verified} value={summary.verifiedCount} icon={<CheckCircle2 size={16} />} tone="success" />
        <StatCard label={t.history.awaitingReview} value={summary.pendingCount} icon={<ShieldAlert size={16} />} tone="warning" />
        <StatCard label={t.history.reports} value={summary.reportCount} icon={<FileText size={16} />} tone="info" />
        <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-4">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{t.history.aiTrend}</p>
          <div className="mt-1.5 flex items-center gap-2">
            <Badge variant={trendTone as any} icon={trendIcon}>
              {summary.aiStageTrend ? t.history.trends[summary.aiStageTrend] : t.history.noTrend}
            </Badge>
          </div>
          <p className="mt-1.5 text-[11px] text-slate-500">
            {summary.firstScreeningDate ? formatDate(summary.firstScreeningDate, false) : "—"}
            {" → "}
            {summary.lastScreeningDate ? formatDate(summary.lastScreeningDate, false) : "—"}
          </p>
        </div>
      </div>

      {/* Image comparison */}
      <Card className="mt-4">
        <CardHeader title={t.history.compareTitle} icon={<ImageIcon size={18} />} />
        {timeline.length < 2 ? (
          <p className="text-xs text-slate-500">{t.history.compareNeedsTwo}</p>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2">
              <SelectScreening
                label={t.history.compareA}
                value={compareA}
                options={timeline}
                onChange={(v) => setCompareA(v)}
                t={t}
              />
              <SelectScreening
                label={t.history.compareB}
                value={compareB}
                options={timeline}
                onChange={(v) => setCompareB(v)}
                t={t}
              />
            </div>

            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <ComparePane entry={entryA} labels={labels} t={t} />
              <ComparePane entry={entryB} labels={labels} t={t} />
            </div>

            {entryA && entryB && (
              <div className="mt-4 overflow-x-auto rounded-xl border border-white/[0.06]">
                <table className="drv-table">
                  <thead>
                    <tr>
                      <th>{t.history.comparisonMetric}</th>
                      <th>{t.history.compareA}</th>
                      <th>{t.history.compareB}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <ComparisonRow label={t.common.date} a={formatDate(entryA.screeningDate)} b={formatDate(entryB.screeningDate)} />
                    <ComparisonRow
                      label={t.history.aiPrediction}
                      a={entryA.ai ? labels[entryA.ai.predictedClass] ?? entryA.ai.classLabel : "—"}
                      b={entryB.ai ? labels[entryB.ai.predictedClass] ?? entryB.ai.classLabel : "—"}
                    />
                    <ComparisonRow
                      label={t.history.aiConfidence}
                      a={entryA.ai ? pct(entryA.ai.confidence) : "—"}
                      b={entryB.ai ? pct(entryB.ai.confidence) : "—"}
                    />
                    <ComparisonRow
                      label={t.history.imageQuality}
                      a={entryA.ai?.imageQualityStatus ?? "—"}
                      b={entryB.ai?.imageQualityStatus ?? "—"}
                    />
                    <ComparisonRow
                      label={t.history.doctorVerification}
                      a={reviewStatusLabel(t, entryA.verification.reviewStatus)}
                      b={reviewStatusLabel(t, entryB.verification.reviewStatus)}
                    />
                    <ComparisonRow
                      label={t.history.doctorGrade}
                      a={entryA.verification.verifiedGradeLabel ?? "—"}
                      b={entryB.verification.verifiedGradeLabel ?? "—"}
                    />
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </Card>

      {/* Chronological timeline */}
      <Card className="mt-4" pad="p-0">
        <div className="px-5 pt-5">
          <h3 className="flex items-center gap-2 text-base font-semibold text-white">
            <History size={17} className="text-[#7ab4f4]" /> {t.history.timelineTitle}
          </h3>
          <p className="mt-1 text-xs text-slate-500">{t.history.timelineHint}</p>
        </div>

        {timeline.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={ScanEye} title={t.patientDetail.noScreenings} />
          </div>
        ) : (
          <ol className="mt-4 space-y-3 px-5 pb-5">
            {timeline.map((entry, index) => (
              <TimelineItem
                key={entry.id}
                entry={entry}
                index={index}
                total={timeline.length}
                labels={labels}
                t={t}
                onOpenReport={openReport}
                onDownloadReport={downloadReport}
              />
            ))}
          </ol>
        )}
      </Card>

      <Modal open={!!preview} onClose={() => setPreview(null)} title={preview?.name ?? t.common.preview} size="xl">
        <div className="space-y-3">
          {previewError && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200">
              {previewError}
            </div>
          )}
          <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-white/[0.02] p-3">
            <object data={preview?.url} type="application/pdf" className="h-[65vh] w-full" aria-label={preview?.name}>
              <div className="p-6 text-center text-sm text-slate-400">
                {t.history.pdfFallback}
              </div>
            </object>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => setPreview(null)}>{t.common.close}</Button>
            <Button size="sm" icon={<Download size={14} />} onClick={() => preview && downloadReport(preview.url, preview.name)}>
              {t.common.download}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

/* ------------------------------------------------------------------ */

function StatCard({ label, value, icon, tone = "neutral" }: {
  label: string;
  value: number | string;
  icon: React.ReactNode;
  tone?: "neutral" | "success" | "warning" | "info";
}) {
  const toneClass =
    tone === "success" ? "text-emerald-300" :
    tone === "warning" ? "text-amber-200" :
    tone === "info" ? "text-[#9ec1ea]" :
    "text-slate-300";
  return (
    <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-4">
      <div className="flex items-center justify-between">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</p>
        <span className={toneClass}>{icon}</span>
      </div>
      <p className={`mt-1 text-2xl font-bold ${toneClass}`}>{value}</p>
    </div>
  );
}

function SelectScreening({ label, value, options, onChange, t }: {
  label: string;
  value: number | null;
  options: HistoryEntry[];
  onChange: (id: number) => void;
  t: any;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</span>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full rounded-xl border border-white/10 bg-[#0f1a2e] px-3 py-2 text-sm text-slate-100 outline-none focus:border-[#4f8cdb]/60"
      >
        {options.map((entry) => (
          <option key={entry.id} value={entry.id}>
            {formatDate(entry.screeningDate)} · {entry.screeningId}
          </option>
        ))}
      </select>
      <span className="mt-1 block text-[11px] text-slate-600">{t.history.selectHint}</span>
    </label>
  );
}

function ComparePane({ entry, labels, t }: {
  entry: HistoryEntry | null;
  labels: any;
  t: any;
}) {
  if (!entry) {
    return <div className="rounded-2xl border border-dashed border-white/10 p-6 text-center text-xs text-slate-500">{t.history.selectHint}</div>;
  }
  return (
    <div className="rounded-2xl border border-white/[0.07] bg-white/[0.02] p-4">
      <p className="flex items-center gap-2 text-xs font-semibold text-slate-200">
        <CalendarDays size={13} className="text-slate-500" />
        {formatDate(entry.screeningDate)}
      </p>
      <p className="mt-0.5 font-mono text-[11px] text-slate-500">{entry.screeningId}</p>
      <div className="mt-3">
        <AuthedImage
          path={entry.image.url}
          alt={`${t.history.originalImage} — ${entry.screeningId}`}
          className="h-52 w-full rounded-xl object-contain"
          fallbackText={t.history.noImage}
        />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {entry.ai ? (
          <Badge variant={classTone(entry.ai.predictedClass)}>
            {t.history.aiLabel}: {labels[entry.ai.predictedClass] ?? entry.ai.classLabel}
          </Badge>
        ) : (
          <span className="text-[11px] text-slate-500">{t.history.noAiResult}</span>
        )}
        {entry.ai && <span className="text-[11px] text-slate-400">{pct(entry.ai.confidence)}</span>}
      </div>
      <div className="mt-2">
        <Badge variant={reviewBadgeVariant(entry.verification.reviewStatus)}>
          {t.history.doctorLabel}: {reviewStatusLabel(t, entry.verification.reviewStatus)}
        </Badge>
      </div>
    </div>
  );
}

function ComparisonRow({ label, a, b }: { label: string; a: React.ReactNode; b: React.ReactNode }) {
  return (
    <tr>
      <td className="text-xs text-slate-400">{label}</td>
      <td className="text-xs font-medium text-slate-200">{a}</td>
      <td className="text-xs font-medium text-slate-200">{b}</td>
    </tr>
  );
}

function TimelineItem({ entry, index, total, labels, t, onOpenReport, onDownloadReport }: {
  entry: HistoryEntry;
  index: number;
  total: number;
  labels: any;
  t: any;
  onOpenReport: (url: string, name: string) => void;
  onDownloadReport: (url: string, name: string) => void;
}) {
  const [expanded, setExpanded] = useState(index === total - 1);
  const v = entry.verification;
  const hasDoctorNotes = !!(v.observations || v.reviewNotes || v.clinicalAssessment || v.recaptureReason);

  return (
    <li className="relative pl-7">
      {/* timeline rail */}
      <span className="absolute left-[7px] top-2 h-3 w-3 rounded-full border-2 border-[#0b1020] bg-[#4f8cdb]" />
      {index < total - 1 && (
        <span className="absolute left-[13px] top-6 h-full w-px bg-white/[0.08]" />
      )}

      <div className="rounded-2xl border border-white/[0.07] bg-white/[0.02] p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="flex items-center gap-2 text-sm font-semibold text-white">
              <CalendarDays size={14} className="text-slate-500" />
              {formatDate(entry.screeningDate)}
            </p>
            <p className="mt-0.5 font-mono text-[11px] text-slate-500">{entry.screeningId}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {entry.ai ? (
              <>
                <Badge variant={classTone(entry.ai.predictedClass)} icon={<Eye size={12} />}>
                  {t.history.aiLabel}: {labels[entry.ai.predictedClass] ?? entry.ai.classLabel}
                </Badge>
                <Badge variant="neutral">{pct(entry.ai.confidence)}</Badge>
                <Badge variant={qualityVariant(entry.ai.imageQualityStatus)}>
                  {t.history.quality}: {entry.ai.imageQualityStatus}
                </Badge>
              </>
            ) : (
              <span className="text-[11px] text-slate-500">{t.history.noAiResult}</span>
            )}
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-white/[0.06] pt-3">
          <Badge variant={reviewBadgeVariant(v.reviewStatus)}>
            {t.history.doctorLabel}: {reviewStatusLabel(t, v.reviewStatus)}
          </Badge>
          {v.verifiedGradeLabel && (
            <Badge variant="violet">{t.history.doctorGrade}: {v.verifiedGradeLabel}</Badge>
          )}
          {v.doctorName && (
            <span className="text-[11px] text-slate-400">
              {v.doctorName}
              {v.reviewedAt ? ` · ${formatDate(v.reviewedAt)}` : ""}
            </span>
          )}
          {!v.doctorName && (
            <span className="text-[11px] text-slate-500">{t.history.awaitingDoctor}</span>
          )}
        </div>

        {hasDoctorNotes && (
          <div className="mt-3 space-y-2 rounded-xl border border-[#4f8cdb]/15 bg-[#264b79]/10 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9ec1ea]">
              {t.history.doctorRecorded}
            </p>
            {v.clinicalAssessment && (
              <p className="text-xs text-slate-200">
                <span className="text-slate-400">{t.history.clinicalAssessment}: </span>
                {v.clinicalAssessment}
              </p>
            )}
            {v.observations && (
              <p className="text-xs text-slate-200">
                <span className="text-slate-400">{t.history.observations}: </span>
                {v.observations}
              </p>
            )}
            {v.reviewNotes && (
              <p className="text-xs text-slate-200">
                <span className="text-slate-400">{t.history.reviewNotes}: </span>
                {v.reviewNotes}
              </p>
            )}
            {v.recaptureReason && (
              <p className="text-xs text-amber-200">
                <span className="text-amber-300/70">{t.history.recaptureReason}: </span>
                {v.recaptureReason}
              </p>
            )}
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Link
            to={`/screenings/${entry.id}`}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#7ab4f4] hover:text-[#38d5f5]"
          >
            {t.history.openScreening} <ArrowRight size={13} />
          </Link>
          {entry.reports.map((report) => (
            <span key={report.id} className="inline-flex items-center gap-1">
              <Button variant="ghost" size="sm" icon={<FileText size={13} />} onClick={() => onOpenReport(report.previewUrl, report.fileName)}>
                {t.history.openReport}
              </Button>
              <Button variant="ghost" size="sm" icon={<Download size={13} />} onClick={() => onDownloadReport(report.downloadUrl, report.fileName)}>
                {t.common.download}
              </Button>
            </span>
          ))}
          {entry.reports.length > 0 && (
            <button
              onClick={() => setExpanded((v2) => !v2)}
              className="text-[11px] font-medium text-slate-500 transition hover:text-slate-300"
            >
              {expanded ? t.history.hideReports : t.history.showReports}
            </button>
          )}
        </div>

        {expanded && entry.reports.length > 0 && (
          <div className="mt-2 space-y-1.5 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
            {entry.reports.map((report) => (
              <div key={report.id} className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                <span className="font-mono">{report.reportId}</span>
                <span>{report.generatedAt ? formatDate(report.generatedAt) : "—"}</span>
                <span className="inline-flex items-center gap-2">
                  <button onClick={() => onOpenReport(report.previewUrl, report.fileName)} className="font-semibold text-[#7ab4f4] hover:text-[#38d5f5]">
                    {t.common.preview}
                  </button>
                  <button onClick={() => onDownloadReport(report.downloadUrl, report.fileName)} className="font-semibold text-[#7ab4f4] hover:text-[#38d5f5]">
                    {t.common.download}
                  </button>
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </li>
  );
}
