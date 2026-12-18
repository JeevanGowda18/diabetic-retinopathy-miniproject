import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Brain,
  CalendarDays,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Gauge,
  Languages,
  Layers,
  Mail,
  MessageSquare,
  RefreshCw,
  ScanEye,
  ShieldCheck,
  Stethoscope,
  XCircle,
} from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n, useClassDescriptions, useClassLabels } from "@/i18n/I18nProvider";
import {
  useEmailReport,
  useGenerateReport,
  usePatient,
  usePrediction,
  useRecordReferral,
  useReports,
  useSaveReview,
  useScreening,
} from "@/hooks/useApi";
import { apiErrorMessage, downloadFile } from "@/api/client";
import { PdfPreviewModal } from "@/components/ui/PdfPreviewModal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { PageLoader } from "@/components/ui/Spinner";
import { Modal } from "@/components/ui/Modal";
import { Textarea } from "@/components/ui/Textarea";
import { Input } from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import { GradCamViewer } from "@/components/results/GradCamViewer";
import { AnatomicalAnalysis } from "@/components/results/AnatomicalAnalysis";
import { ProbabilityBars } from "@/components/results/ProbabilityBars";
import { reviewStatusLabel } from "@/utils/reviewStatus";
import { formatBytes, formatDate, isValidEmail, pct, qualityVariant } from "@/utils/format";

const ConfidenceRing: React.FC<{ value: number; label: string }> = ({ value, label }) => {
  const r = 44;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative h-[120px] w-[120px]">
      <svg viewBox="0 0 110 110" className="h-full w-full -rotate-90">
        <circle cx="55" cy="55" r={r} fill="none" stroke="rgba(255,255,255,0.07)" strokeWidth="8" />
        <circle
          cx="55"
          cy="55"
          r={r}
          fill="none"
          stroke="url(#confGrad)"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={`${c * Math.max(0, Math.min(1, value))} ${c}`}
        />
        <defs>
          <linearGradient id="confGrad" x1="0" y1="0" x2="1" y2="1">
            <stop stopColor="#38d5f5" />
            <stop offset="1" stopColor="#8a5cf0" />
          </linearGradient>
        </defs>
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-bold text-white">{pct(value)}</span>
        <span className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">{label}</span>
      </div>
    </div>
  );
};

export default function ResultsPage() {
  const { id } = useParams();
  const screeningId = Number(id);
  const { t } = useI18n();
  const labels = useClassLabels();
  const descriptions = useClassDescriptions();
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const { data: screening, isLoading, isError } = useScreening(screeningId);
  const { data: prediction } = usePrediction(screeningId);
  const { data: patient } = usePatient(screening?.patientId);
  const { data: reportsData } = useReports();

  const reviewMut = useSaveReview();
  const referralMut = useRecordReferral();
  const reportMut = useGenerateReport();
  const emailMut = useEmailReport();

  const [observations, setObservations] = useState("");
  const [referral, setReferral] = useState(false);
  const [emailOpen, setEmailOpen] = useState(false);
  const [recipient, setRecipient] = useState("");
  const [emailError, setEmailError] = useState<string | null>(null);
  const [generatedReport, setGeneratedReport] = useState<any | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [pdfPath, setPdfPath] = useState<string | null>(null);

  const isDoctor = user?.role === "doctor" || user?.role === "admin";
  const latestReview = screening?.reviews?.length ? screening.reviews[screening.reviews.length - 1] : null;

  const report = useMemo(() => {
    if (generatedReport) return generatedReport;
    return (reportsData?.items ?? []).find((r: any) => r.screeningId === screening?.id) ?? null;
  }, [generatedReport, reportsData, screening?.id]);

  useEffect(() => {
    if (patient?.email && !recipient) setRecipient(patient.email);
  }, [patient?.email, recipient]);

  useEffect(() => {
    if (latestReview?.observations) setObservations(latestReview.observations);
    if (latestReview?.referralInitiated) setReferral(true);
  }, [latestReview?.observations, latestReview?.referralInitiated]);

  if (isLoading) return <PageLoader text={t.common.loading} />;
  if (isError || !screening) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" icon={<ArrowLeft size={16} />} onClick={() => navigate("/screenings")}>{t.results.backToScreenings}</Button>
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">{t.errors.notFound}</div>
      </div>
    );
  }

  const pred = prediction ?? screening.prediction ?? null;
  const predictedClass = pred?.predictedClass ?? 0;
  const confidence = pred?.confidence ?? 0;
  const probabilities = prediction?.probabilities ?? [];
  const quality = prediction?.imageQualityStatus ?? "good";

  const saveReview = async (status: "confirmed" | "rejected") => {
    setReviewError(null);
    try {
      await reviewMut.mutateAsync({
        id: screening.id,
        data: { status, observations: observations || null, referralInitiated: referral },
      });
      toast.success(t.toasts.reviewSaved);
    } catch (err) {
      setReviewError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const recordReferral = async () => {
    try {
      await referralMut.mutateAsync(screening.id);
      setReferral(true);
      toast.success(t.toasts.referralSaved);
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const generate = async () => {
    try {
      const res = await reportMut.mutateAsync(screening.id);
      setGeneratedReport(res.data.data);
      toast.success(t.toasts.reportGenerated);
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const sendEmail = async () => {
    setEmailError(null);
    if (!report) {
      setEmailError(t.reports.generateDesc);
      return;
    }
    if (!isValidEmail(recipient)) {
      setEmailError(t.errors.invalidEmail);
      return;
    }
    try {
      const res = await emailMut.mutateAsync({ id: report.id, recipient });
      toast.success(t.toasts.emailSent);
      setEmailOpen(false);
    } catch (err) {
      setEmailError(apiErrorMessage(err, t.errors.emailNotConfigured));
    }
  };

  return (
    <div>
      <button
        onClick={() => navigate("/screenings")}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white"
      >
        <ArrowLeft size={14} /> {t.results.backToScreenings}
      </button>

      <PageHeader
        title={`${t.results.title} · ${screening.screeningId}`}
        subtitle={`${screening.patientName ?? patient?.name ?? ""} · ${formatDate(screening.screeningDate)}`}
        icon={<ScanEye size={22} />}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<Languages size={15} />} onClick={() => navigate(`/screenings/${screening.id}/explain`)}>
              {t.results.explain}
            </Button>
            <Button size="sm" variant="secondary" icon={<FileText size={15} />} onClick={generate} loading={reportMut.isPending}>
              {report ? t.results.reportReady : t.results.generateReport}
            </Button>
          </>
        }
      />

      {/* Review status banner — the same six states as everywhere else */}
      {screening.reviewStatus === "confirmed" ? (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-emerald-500/25 bg-emerald-500/[0.07] px-4 py-3">
          <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-300" />
          <div>
            <p className="text-sm font-semibold text-emerald-200">{reviewStatusLabel(t, screening.reviewStatus)}</p>
            {latestReview && (
              <p className="mt-0.5 text-xs text-emerald-200/70">
                {t.results.reviewedBy}: {latestReview.doctorName ?? `#${latestReview.doctorId}`}
                {latestReview.observations ? ` · ${latestReview.observations}` : ""}
              </p>
            )}
          </div>
        </div>
      ) : screening.reviewStatus === "rejected" ? (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-rose-500/25 bg-rose-500/[0.07] px-4 py-3">
          <XCircle size={18} className="mt-0.5 shrink-0 text-rose-300" />
          <div>
            <p className="text-sm font-semibold text-rose-200">{reviewStatusLabel(t, screening.reviewStatus)}</p>
            {latestReview?.observations && <p className="mt-0.5 text-xs text-rose-200/70">{latestReview.observations}</p>}
          </div>
        </div>
      ) : screening.reviewStatus === "modified" ? (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-violet-500/25 bg-violet-500/[0.07] px-4 py-3">
          <Stethoscope size={18} className="mt-0.5 shrink-0 text-violet-300" />
          <div>
            <p className="text-sm font-semibold text-violet-200">{reviewStatusLabel(t, screening.reviewStatus)}</p>
            {latestReview?.doctorGradeLabel && (
              <p className="mt-0.5 text-xs text-violet-200/70">
                {t.review.doctorGrade}: {latestReview.doctorGradeLabel}
              </p>
            )}
          </div>
        </div>
      ) : screening.reviewStatus === "recapture_required" ? (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-rose-500/25 bg-rose-500/[0.07] px-4 py-3">
          <RefreshCw size={18} className="mt-0.5 shrink-0 text-rose-300" />
          <div>
            <p className="text-sm font-semibold text-rose-200">{reviewStatusLabel(t, screening.reviewStatus)}</p>
            {latestReview?.recaptureReason && (
              <p className="mt-0.5 text-xs text-rose-200/70">{latestReview.recaptureReason}</p>
            )}
          </div>
        </div>
      ) : screening.reviewStatus === "in_progress" ? (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-[#4f8cdb]/30 bg-[#264b79]/25 px-4 py-3">
          <Eye size={18} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
          <div>
            <p className="text-sm font-semibold text-[#9ec1ea]">{reviewStatusLabel(t, screening.reviewStatus)}</p>
            <p className="mt-0.5 text-xs text-slate-400">{t.results.notDiagnosis}</p>
          </div>
        </div>
      ) : (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-amber-500/25 bg-amber-500/[0.06] px-4 py-3">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-300" />
          <div>
            <p className="text-sm font-semibold text-amber-200">{reviewStatusLabel(t, screening.reviewStatus)}</p>
            <p className="mt-0.5 text-xs text-amber-200/70">{t.results.notDiagnosis}</p>
          </div>
        </div>
      )}

      {quality !== "good" && (
        <div className="mb-4 flex items-start gap-3 rounded-2xl border border-orange-500/25 bg-orange-500/[0.06] px-4 py-3">
          <Gauge size={18} className="mt-0.5 shrink-0 text-orange-300" />
          <p className="text-xs leading-relaxed text-orange-200/90">{t.results.qualityWarning}</p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader title={t.results.gradcamTitle} subtitle={t.results.gradcamDesc} icon={<Brain size={18} />} />
            <GradCamViewer
              imageUrl={screening.imageUrl}
              gradcamUrl={screening.gradcamPath}
              heatmapUrl={screening.gradcamHeatmapPath}
              explanation={screening.gradcamExplanation}
              alt={t.results.patientInfo}
              opacityLabel={t.results.opacity}
              originalLabel={t.results.original}
              heatmapLabel={t.results.heatmap}
              unavailableText={t.results.gradcamUnavailable}
            />
          </Card>

          <Card>
            <CardHeader
              title={t.anatomy.title}
              subtitle={t.anatomy.subtitle}
              icon={<Layers size={18} />}
              action={
                <Badge variant="neutral" className="text-[10px]">
                  {t.anatomy.referenceOnly}
                </Badge>
              }
            />
            <AnatomicalAnalysis
              imageUrl={screening.imageUrl}
              alt={t.results.patientInfo}
              unavailableText={t.results.gradcamUnavailable}
            />
          </Card>
        </div>

        <div className="space-y-4">
          <Card glow>
            <CardHeader
              title={t.results.aiPrediction}
              subtitle={t.results.subtitle}
              icon={<ScanEye size={18} />}
              action={<Badge variant={qualityVariant(quality)}>{quality === "good" ? t.results.qualityGood : quality === "ungradable" ? t.results.qualityUngradable : t.results.qualityReview}</Badge>}
            />
            {!pred ? (
              <div className="rounded-xl border border-amber-500/25 bg-amber-500/[0.06] px-4 py-3 text-sm text-amber-200">
                {t.results.noPrediction}
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">{t.results.aiPrediction}</p>
                    <p className="mt-1 text-2xl font-bold tracking-tight text-white">{labels[predictedClass] ?? pred.classLabel}</p>
                    <p className="mt-1 max-w-[280px] text-xs leading-relaxed text-slate-400">{descriptions[predictedClass]}</p>
                  </div>
                  <ConfidenceRing value={confidence} label={t.results.confidence} />
                </div>

                <div className="mt-5 grid grid-cols-2 gap-2 text-[11px]">
                  <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                    <p className="text-slate-500">{t.results.modelInfo}</p>
                    <p className="mt-0.5 font-medium text-slate-200">{prediction?.modelArch ?? "CNN"}</p>
                  </div>
                  <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                    <p className="text-slate-500">{t.results.inferenceTime}</p>
                    <p className="mt-0.5 font-medium text-slate-200">
                      {prediction?.inferenceTimeMs != null ? `${Math.round(prediction.inferenceTimeMs)} ms` : "—"}
                    </p>
                  </div>
                </div>

                <div className="mt-4 rounded-xl border border-rose-500/20 bg-rose-500/[0.05] px-3.5 py-2.5 text-[11px] leading-relaxed text-rose-200/80">
                  {t.results.notDiagnosis}
                </div>
              </>
            )}
          </Card>

          <Card>
            <CardHeader title={t.results.classProbabilities} icon={<Gauge size={18} />} />
            {probabilities.length ? (
              <ProbabilityBars probabilities={probabilities} labels={labels} predicted={predictedClass} />
            ) : (
              <p className="text-xs text-slate-500">{t.results.noPrediction}</p>
            )}
          </Card>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader
            title={t.results.patientInfo}
            icon={<Stethoscope size={18} />}
            action={<Link to={`/patients/${screening.patientId}`} className="text-xs font-semibold text-[#7ab4f4] hover:text-[#38d5f5]">{t.common.view}</Link>}
          />
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.name}</dt>
              <dd className="mt-0.5 font-medium text-white">{patient?.name ?? screening.patientName ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.patients.patientIdLabel}</dt>
              <dd className="mt-0.5 font-mono text-xs text-slate-300">{patient?.patientId ?? screening.patientCode ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.age} / {t.common.gender}</dt>
              <dd className="mt-0.5 text-slate-300">{patient?.age != null ? `${patient.age} ${t.patients.years}` : "—"} · {patient?.gender ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.phone}</dt>
              <dd className="mt-0.5 text-slate-300">{patient?.phone ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.results.screeningInfo}</dt>
              <dd className="mt-0.5 font-mono text-xs text-slate-300">{screening.screeningId}</dd>
            </div>
            <div>
              <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.date}</dt>
              <dd className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-300"><CalendarDays size={12} /> {formatDate(screening.screeningDate)}</dd>
            </div>
          </dl>
        </Card>

        <Card>
          <CardHeader
            title={t.results.doctorReview}
            icon={<MessageSquare size={18} />}
            action={<Badge variant={reviewBadgeVariant(screening.reviewStatus)}>{screening.reviewStatus === "confirmed" ? t.results.confirmed : screening.reviewStatus === "rejected" ? t.results.rejected : t.results.pending}</Badge>}
          />
          {isDoctor ? (
            <div className="space-y-3">
              <Textarea
                label={t.results.observations}
                rows={3}
                placeholder={t.results.observationsPlaceholder}
                value={observations}
                onChange={(e) => setObservations(e.target.value)}
              />
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input type="checkbox" checked={referral} onChange={(e) => setReferral(e.target.checked)} className="h-4 w-4 rounded border-white/20 bg-white/5 accent-[#38d5f5]" />
                {t.results.referral}
              </label>
              {reviewError && <p className="text-xs text-rose-300">{reviewError}</p>}
              <div className="flex flex-wrap gap-2">
                <Button size="sm" icon={<CheckCircle2 size={15} />} loading={reviewMut.isPending} onClick={() => saveReview("confirmed")}>
                  {t.results.confirmReview}
                </Button>
                <Button size="sm" variant="danger" icon={<XCircle size={15} />} loading={reviewMut.isPending} onClick={() => saveReview("rejected")}>
                  {t.results.rejectReview}
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                <p className="text-[11px] leading-relaxed text-slate-400">{t.results.staffNote}</p>
              </div>
              <Button size="sm" variant="secondary" icon={<Stethoscope size={15} />} loading={referralMut.isPending} disabled={referral} onClick={recordReferral}>
                {referral ? t.results.referralDone : t.results.referral}
              </Button>
            </div>
          )}
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title={t.reports.title} icon={<FileText size={18} />} />
        {report ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-white">{report.reportId}</p>
              <p className="text-[11px] text-slate-500">
                {formatDate(report.generatedAt)} · {formatBytes(report.fileSize)} · v{report.version}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" icon={<FileText size={14} />} onClick={() => setPdfPath(`/api/reports/${report.id}/preview`)}>
                {t.reports.preview}
              </Button>
              <Button size="sm" variant="secondary" icon={<Download size={14} />} onClick={() => downloadFile(`/api/reports/${report.id}/download`, `${report.reportId}.pdf`)}>
                {t.reports.download}
              </Button>
              <Button size="sm" icon={<Mail size={14} />} onClick={() => { setEmailError(null); setEmailOpen(true); }}>
                {t.reports.sendEmail}
              </Button>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-slate-500">{t.reports.generateDesc}</p>
            <Button size="sm" variant="secondary" icon={<FileText size={14} />} loading={reportMut.isPending} onClick={generate}>
              {t.reports.generateBtn}
            </Button>
          </div>
        )}
      </Card>

      <PdfPreviewModal
        open={!!pdfPath}
        onClose={() => setPdfPath(null)}
        path={pdfPath}
        title={t.reports.preview}
        closeLabel={t.common.close}
        downloadLabel={t.common.download}
        downloadName={report ? `${report.reportId}.pdf` : "report.pdf"}
        openLabel={t.common.openInNewTab}
      />

      <Modal
        open={emailOpen}
        onClose={() => setEmailOpen(false)}
        title={t.results.emailTitle}
        subtitle={t.reports.emailDesc}
        footer={
          <>
            <Button variant="ghost" onClick={() => setEmailOpen(false)}>{t.common.cancel}</Button>
            <Button icon={<Mail size={15} />} loading={emailMut.isPending} onClick={sendEmail}>{t.reports.sendEmail}</Button>
          </>
        }
      >
        <div className="space-y-3">
          <Input
            label={t.reports.recipient}
            type="email"
            value={recipient}
            onChange={(e) => setRecipient(e.target.value)}
            placeholder="patient@example.com"
          />
          {report && <p className="text-[11px] text-slate-500">{report.reportId} · {t.reports.attached}</p>}
          {emailError && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200" role="alert">
              {emailError}
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
