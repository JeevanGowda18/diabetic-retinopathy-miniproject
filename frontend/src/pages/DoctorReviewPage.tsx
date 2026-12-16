import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Brain,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Eye,
  FileText,
  Gauge,
  History,
  ImageOff,
  Info,
  Layers,
  RefreshCw,
  Save,
  ShieldCheck,
  Stethoscope,
  XCircle,
} from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n, useClassLabels } from "@/i18n/I18nProvider";
import {
  useReviewQueue,
  useReviewWorkspace,
  useSaveTreatmentGuidance,
  useStartReview,
  useSubmitReview,
} from "@/hooks/useApi";
import { apiErrorMessage } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { Textarea } from "@/components/ui/Textarea";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { useToast } from "@/components/ui/Toast";
import { AuthedImage } from "@/components/ui/AuthedImage";
import { ProbabilityBars } from "@/components/results/ProbabilityBars";
import { reviewStatusHint, reviewStatusLabel } from "@/utils/reviewStatus";
import { formatDate, pct, qualityVariant } from "@/utils/format";

type Decision = "confirmed" | "modified" | "rejected" | "recapture_required";

/** Which of the three renderings of the fundus image is on screen. */
type ViewMode = "original" | "enhanced" | "gradcam";

const ConfidenceRing: React.FC<{ value: number; label: string }> = ({ value, label }) => {
  const r = 44;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative h-[116px] w-[116px]">
      <svg viewBox="0 0 110 110" className="h-full w-full -rotate-90">
        <circle cx="55" cy="55" r={r} fill="none" stroke="rgba(255,255,255,0.07)" strokeWidth="8" />
        <circle
          cx="55"
          cy="55"
          r={r}
          fill="none"
          stroke="url(#reviewConfGrad)"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={`${c * Math.max(0, Math.min(1, value))} ${c}`}
        />
        <defs>
          <linearGradient id="reviewConfGrad" x1="0" y1="0" x2="1" y2="1">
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

/* ------------------------------------------------------------------ */
/* Queue view                                                         */
/* ------------------------------------------------------------------ */

function ReviewQueue({ onOpen }: { onOpen: (id: number) => void }) {
  const { t } = useI18n();
  const labels = useClassLabels();
  const [statusFilter, setStatusFilter] = useState("");
  const { data, isLoading, isError, error, refetch } = useReviewQueue(
    statusFilter ? { reviewStatus: statusFilter } : {},
  );

  const items: any[] = data?.items ?? [];

  return (
    <>
      <PageHeader
        title={t.review.queueTitle}
        subtitle={t.review.queueSubtitle}
        icon={<ClipboardCheck size={22} />}
        actions={
          <Button variant="secondary" size="sm" icon={<RefreshCw size={15} />} onClick={() => refetch()}>
            {t.common.refresh}
          </Button>
        }
      />

      <div className="mb-4 flex flex-wrap gap-2">
        {["", "pending", "in_progress", "confirmed", "modified", "rejected", "recapture_required"].map((s) => (
          <button
            key={s || "all"}
            onClick={() => setStatusFilter(s)}
            className={`rounded-full border px-3 py-1.5 text-[11px] font-semibold transition ${
              statusFilter === s
                ? "border-[#4f8cdb]/60 bg-[#264b79]/50 text-white"
                : "border-white/10 bg-white/[0.03] text-slate-400 hover:text-slate-200"
            }`}
          >
            {s ? reviewStatusLabel(t, s) : t.common.all}
          </button>
        ))}
      </div>

      {isLoading ? (
        <PageLoader text={t.common.loading} />
      ) : isError ? (
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">
          {apiErrorMessage(error, t.errors.loadFailed)}
        </div>
      ) : items.length === 0 ? (
        <EmptyState icon={ClipboardCheck} title={t.review.emptyQueue} description={t.review.queueSubtitle} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {items.map((s) => (
            <button
              key={s.id}
              onClick={() => onOpen(s.id)}
              className="drv-panel rounded-2xl p-4 text-left transition hover:border-[#4f8cdb]/40 hover:bg-white/[0.03]"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-white">{s.patientName ?? "—"}</p>
                  <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                    {s.patientCode ?? "—"} · {s.screeningId}
                  </p>
                </div>
                <Badge variant={reviewBadgeVariant(s.reviewStatus)}>
                  {reviewStatusLabel(t, s.reviewStatus)}
                </Badge>
              </div>
              <div className="mt-3 flex items-center justify-between text-[11px] text-slate-500">
                <span className="flex items-center gap-1.5">
                  <CalendarDays size={12} /> {formatDate(s.screeningDate)}
                </span>
                <span className="truncate">
                  {s.prediction
                    ? `${labels[s.prediction.predictedClass] ?? s.prediction.classLabel} · ${pct(s.prediction.confidence)}`
                    : t.results.noPrediction}
                </span>
              </div>
            </button>
          ))}
        </div>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ */
/* Workspace view                                                     */
/* ------------------------------------------------------------------ */

function ReviewWorkspace({ screeningId }: { screeningId: number }) {
  const { t } = useI18n();
  const labels = useClassLabels();
  const { user } = useAuth();
  const toast = useToast();

  const { data, isLoading, isError, error, refetch } = useReviewWorkspace(screeningId);
  const startMut = useStartReview();
  const submitMut = useSubmitReview();
  const guidanceMut = useSaveTreatmentGuidance();

  const [view, setView] = useState<ViewMode>("original");
  const [decision, setDecision] = useState<Decision | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Doctor-authored fields — never auto-populated from the AI result.
  const [doctorGrade, setDoctorGrade] = useState<string>("");
  const [clinicalAssessment, setClinicalAssessment] = useState("");
  const [observations, setObservations] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");
  const [recaptureReason, setRecaptureReason] = useState("");
  const [referralInitiated, setReferralInitiated] = useState(false);

  // Treatment guidance — doctor only, never pre-filled from the AI result.
  const [gAssessment, setGAssessment] = useState("");
  const [gNextSteps, setGNextSteps] = useState("");
  const [gFollowUp, setGFollowUp] = useState("");
  const [gReferral, setGReferral] = useState(false);
  const [gReferralNotes, setGReferralNotes] = useState("");
  const [gFollowUpDate, setGFollowUpDate] = useState("");
  const [gPlan, setGPlan] = useState("");

  const isDoctor = user?.role === "doctor" || user?.role === "admin";
  const canSaveGuidance = user?.role === "doctor";

  useEffect(() => {
    if (!data) return;
    // Prefill from an existing review of *this* doctor only.
    const own = (data.reviews ?? []).find((r: any) => r.doctorId === user?.id) ?? data.review ?? null;
    if (own) {
      setDoctorGrade(own.doctorGrade != null ? String(own.doctorGrade) : "");
      setClinicalAssessment(own.clinicalAssessment ?? "");
      setObservations(own.observations ?? "");
      setReviewNotes(own.reviewNotes ?? "");
      setRecaptureReason(own.recaptureReason ?? "");
      setReferralInitiated(!!own.referralInitiated);
    }
    const g = data.treatmentGuidance;
    if (g) {
      setGAssessment(g.clinicalAssessment ?? "");
      setGNextSteps(g.recommendedNextSteps ?? "");
      setGFollowUp(g.followUpInstructions ?? "");
      setGReferral(!!g.referralRecommended);
      setGReferralNotes(g.referralNotes ?? "");
      setGFollowUpDate(g.followUpDate ?? "");
      setGPlan(g.treatmentPlan ?? "");
    }
  }, [data, user?.id]);

  const screening = data?.screening;
  const prediction = data?.prediction;
  const patient = data?.patient;
  const review = data?.review;
  const guidance = data?.treatmentGuidance;
  const history = data?.history ?? [];

  const aiGrade = prediction?.predictedClass ?? null;
  const status = screening?.reviewStatus ?? "pending";

  const imageFor: Record<ViewMode, string | null> = useMemo(
    () => ({
      original: screening?.imageUrl ?? null,
      enhanced: screening?.enhancedImageUrl ?? null,
      gradcam: screening?.gradcamPath ?? null,
    }),
    [screening?.imageUrl, screening?.enhancedImageUrl, screening?.gradcamPath],
  );

  const submitDecision = async () => {
    if (!decision) return;
    setFormError(null);
    const payload: Record<string, unknown> = {
      decision,
      clinicalAssessment: clinicalAssessment || null,
      observations: observations || null,
      reviewNotes: reviewNotes || null,
      referralInitiated,
    };
    if (decision === "modified") {
      if (!doctorGrade) {
        setFormError(t.review.modifyText);
        setConfirmOpen(false);
        return;
      }
      payload.doctorGrade = Number(doctorGrade);
    }
    if (decision === "recapture_required") {
      if (!recaptureReason.trim()) {
        setFormError(t.review.recaptureReason);
        setConfirmOpen(false);
        return;
      }
      payload.recaptureReason = recaptureReason.trim();
    }
    try {
      await submitMut.mutateAsync({ id: screeningId, data: payload });
      toast.success(t.review.decisionSaved);
      setConfirmOpen(false);
      setDecision(null);
      void refetch();
    } catch (err) {
      setFormError(apiErrorMessage(err, t.common.somethingWrong));
      setConfirmOpen(false);
    }
  };

  const saveGuidance = async () => {
    setFormError(null);
    try {
      await guidanceMut.mutateAsync({
        id: screeningId,
        data: {
          clinicalAssessment: gAssessment || null,
          recommendedNextSteps: gNextSteps || null,
          followUpInstructions: gFollowUp || null,
          referralRecommended: gReferral,
          referralNotes: gReferralNotes || null,
          followUpDate: gFollowUpDate || null,
          treatmentPlan: gPlan || null,
        },
      });
      toast.success(t.review.guidanceSaved);
      void refetch();
    } catch (err) {
      setFormError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const startReview = async () => {
    try {
      await startMut.mutateAsync(screeningId);
      toast.success(t.review.startReview);
      void refetch();
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  if (isLoading) return <PageLoader text={t.common.loading} />;
  if (isError || !data || !screening) {
    return (
      <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">
        {apiErrorMessage(error, t.errors.notFound)}
      </div>
    );
  }

  const quality = prediction?.imageQualityStatus ?? "good";
  const probabilities = prediction?.probabilities ?? [];
  const isUnderReview = status === "in_progress";

  const decisionLabels: Record<Decision, string> = {
    confirmed: t.review.confirm,
    modified: t.review.modify,
    rejected: t.review.reject,
    recapture_required: t.review.recapture,
  };

  const confirmText: Record<Decision, string> = {
    confirmed: t.review.confirmText,
    modified: t.review.modifyText,
    rejected: t.review.rejectText,
    recapture_required: t.review.recaptureText,
  };

  return (
    <>
      <button
        onClick={() => (window.history.length > 1 ? window.history.back() : undefined)}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white"
      >
        <ArrowLeft size={14} /> {t.review.queueTitle}
      </button>

      <PageHeader
        title={`${patient?.name ?? screening.patientName ?? "—"} · ${screening.screeningId}`}
        subtitle={`${patient?.patientId ?? screening.patientCode ?? ""} · ${formatDate(screening.screeningDate)}`}
        icon={<Stethoscope size={22} />}
        actions={
          <>
            <Badge variant={reviewBadgeVariant(status)}>{reviewStatusLabel(t, status)}</Badge>
            <Link
              to={`/screenings/${screening.id}`}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.06] px-4 py-2 text-sm text-slate-100 transition hover:bg-white/[0.12]"
            >
              <FileText size={15} /> {t.results.title}
            </Link>
          </>
        }
      />

      {/* Status banner */}
      <div
        className={`mb-4 flex items-start gap-3 rounded-2xl border px-4 py-3 ${
          status === "confirmed"
            ? "border-emerald-500/25 bg-emerald-500/[0.07]"
            : status === "rejected" || status === "recapture_required"
              ? "border-rose-500/25 bg-rose-500/[0.07]"
              : status === "modified"
                ? "border-violet-500/25 bg-violet-500/[0.07]"
                : status === "in_progress"
                  ? "border-[#4f8cdb]/30 bg-[#264b79]/25"
                  : "border-amber-500/25 bg-amber-500/[0.06]"
        }`}
      >
        {status === "confirmed" ? (
          <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-300" />
        ) : status === "rejected" || status === "recapture_required" ? (
          <XCircle size={18} className="mt-0.5 shrink-0 text-rose-300" />
        ) : status === "in_progress" ? (
          <Eye size={18} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
        ) : (
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-300" />
        )}
        <div className="min-w-0">
          <p className="text-sm font-semibold text-white">{reviewStatusLabel(t, status)}</p>
          <p className="mt-0.5 text-xs text-slate-400">{reviewStatusHint(t, status)}</p>
          {review && (
            <p className="mt-1 text-[11px] text-slate-500">
              {t.review.reviewedBy}: {review.doctorName ?? `#${review.doctorId}`}
              {review.decidedAt ? ` · ${t.review.reviewedAt}: ${formatDate(review.decidedAt)}` : ""}
            </p>
          )}
        </div>
      </div>

      {formError && (
        <div className="mb-4 rounded-2xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200" role="alert">
          {formError}
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-[1.15fr_1fr]">
        {/* ---------------- Images + AI findings ---------------- */}
        <div className="space-y-4">
          <Card>
            <CardHeader
              title={t.review.originalImage}
              subtitle={t.review.enhancedDesc}
              icon={<Eye size={18} />}
              action={
                <div className="flex gap-1.5">
                  {([
                    ["original", t.review.originalImage],
                    ["enhanced", t.review.enhancedImage],
                    ["gradcam", t.results.heatmap],
                  ] as Array<[ViewMode, string]>).map(([key, label]) => (
                    <button
                      key={key}
                      onClick={() => setView(key)}
                      disabled={!imageFor[key]}
                      className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition disabled:cursor-not-allowed disabled:opacity-35 ${
                        view === key
                          ? "bg-[#264b79]/60 text-white"
                          : "bg-white/[0.04] text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              }
            />
            <div className="relative mx-auto aspect-square w-full max-w-[460px] overflow-hidden rounded-2xl border border-white/10 bg-[#05070f]">
              <AuthedImage
                path={imageFor[view]}
                alt={`${t.review.originalImage} — ${screening.screeningId}`}
                className="absolute inset-0 h-full w-full object-contain"
                fallbackText={view === "enhanced" ? t.review.enhancedUnavailable : t.results.gradcamUnavailable}
              />
              {view === "gradcam" && (
                <div className="pointer-events-none absolute left-3 top-3 flex gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-slate-300 backdrop-blur">
                    <Eye size={11} /> {t.results.original}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-md bg-[#8a5cf0]/30 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-violet-200 backdrop-blur">
                    <Layers size={11} /> {t.results.heatmap}
                  </span>
                </div>
              )}
            </div>
            {data.enhancedImageError && (
              <p className="mt-3 flex items-start gap-2 rounded-xl border border-amber-500/20 bg-amber-500/[0.05] px-3.5 py-2.5 text-[11px] text-amber-200/90">
                <ImageOff size={13} className="mt-0.5 shrink-0" />
                {t.review.enhancedUnavailable} {data.enhancedImageError}
              </p>
            )}
          </Card>

          {/* AI findings — clearly separated from the doctor's findings */}
          <Card>
            <CardHeader
              title={t.review.aiFindings}
              subtitle={t.review.aiFindingsDesc}
              icon={<Brain size={18} />}
              action={
                <span className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  AI
                </span>
              }
            />
            {!prediction ? (
              <p className="text-xs text-slate-500">{t.results.noPrediction}</p>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">{t.review.aiGrade}</p>
                    <p className="mt-1 text-2xl font-bold tracking-tight text-white">
                      {labels[prediction.predictedClass] ?? prediction.classLabel}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      Grade {prediction.predictedClass} · {prediction.modelArch}
                    </p>
                  </div>
                  <ConfidenceRing value={prediction.confidence} label={t.results.confidence} />
                </div>

                <div className="mt-5 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <p className="flex items-center gap-2 text-xs font-semibold text-slate-300">
                      <Gauge size={14} className="text-[#7ab4f4]" /> {t.review.imageQuality}
                    </p>
                    <Badge variant={qualityVariant(quality)}>
                      {quality === "good"
                        ? t.results.qualityGood
                        : quality === "ungradable"
                          ? t.results.qualityUngradable
                          : t.results.qualityReview}
                    </Badge>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                      <p className="text-slate-500">{t.review.blurScore}</p>
                      <p className="mt-0.5 font-medium text-slate-200">
                        {prediction.qualityScore != null ? prediction.qualityScore.toFixed(2) : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                      <p className="text-slate-500">{t.results.imageQuality}</p>
                      <p className="mt-0.5 font-medium capitalize text-slate-200">{quality}</p>
                    </div>
                  </div>
                </div>

                <div className="mt-5">
                  <p className="mb-3 text-xs font-semibold text-slate-300">{t.results.classProbabilities}</p>
                  {probabilities.length ? (
                    <ProbabilityBars
                      probabilities={probabilities}
                      labels={labels}
                      predicted={prediction.predictedClass}
                    />
                  ) : (
                    <p className="text-xs text-slate-500">{t.results.noPrediction}</p>
                  )}
                </div>

                <div className="mt-5 rounded-xl border border-rose-500/20 bg-rose-500/[0.05] px-3.5 py-2.5 text-[11px] leading-relaxed text-rose-200/80">
                  {t.results.notDiagnosis}
                </div>
              </>
            )}
          </Card>
        </div>

        {/* ---------------- Doctor findings + actions ---------------- */}
        <div className="space-y-4">
          <Card>
            <CardHeader
              title={t.review.doctorFindings}
              subtitle={t.review.doctorFindingsDesc}
              icon={<Stethoscope size={18} />}
              action={
                <span className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  {t.common.doctor}
                </span>
              }
            />

            {!isDoctor ? (
              <div className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                <p className="text-[11px] leading-relaxed text-slate-400">{t.review.staffReadOnly}</p>
              </div>
            ) : (
              <div className="space-y-3">
                {status === "pending" && (
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/20 bg-amber-500/[0.06] px-3.5 py-3">
                    <p className="text-[11px] leading-relaxed text-amber-200/90">{reviewStatusHint(t, "pending")}</p>
                    <Button size="sm" variant="secondary" icon={<Eye size={14} />} loading={startMut.isPending} onClick={startReview}>
                      {t.review.startReview}
                    </Button>
                  </div>
                )}
                {isUnderReview && review?.startedReviewAt && (
                  <p className="text-[11px] text-slate-500">
                    {t.review.startedAt}: {formatDate(review.startedReviewAt)}
                  </p>
                )}

                <Select
                  label={t.review.doctorGrade}
                  value={doctorGrade}
                  onChange={(e) => setDoctorGrade(e.target.value)}
                  helper={t.review.modifyText}
                >
                  <option value="">— {t.common.none} —</option>
                  {labels.map((label, i) => (
                    <option key={label} value={i}>
                      {label} (Grade {i})
                    </option>
                  ))}
                </Select>

                <Textarea
                  label={t.review.clinicalAssessment}
                  rows={3}
                  placeholder={t.review.clinicalAssessmentPlaceholder}
                  value={clinicalAssessment}
                  onChange={(e) => setClinicalAssessment(e.target.value)}
                />
                <Textarea
                  label={t.review.observations}
                  rows={3}
                  placeholder={t.review.observationsPlaceholder}
                  value={observations}
                  onChange={(e) => setObservations(e.target.value)}
                />
                <Textarea
                  label={t.review.reviewNotes}
                  rows={2}
                  placeholder={t.review.reviewNotesPlaceholder}
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                />
                <Textarea
                  label={t.review.recaptureReason}
                  rows={2}
                  placeholder={t.review.recaptureReasonPlaceholder}
                  value={recaptureReason}
                  onChange={(e) => setRecaptureReason(e.target.value)}
                />
                <label className="flex items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={referralInitiated}
                    onChange={(e) => setReferralInitiated(e.target.checked)}
                    className="h-4 w-4 rounded border-white/20 bg-white/5 accent-[#38d5f5]"
                  />
                  {t.results.referral}
                </label>

                <div className="grid gap-2 border-t border-white/[0.06] pt-3 sm:grid-cols-2">
                  <Button
                    size="sm"
                    icon={<CheckCircle2 size={15} />}
                    disabled={submitMut.isPending}
                    onClick={() => { setDecision("confirmed"); setConfirmOpen(true); }}
                  >
                    {t.review.confirm}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    icon={<Stethoscope size={15} />}
                    disabled={submitMut.isPending}
                    onClick={() => { setDecision("modified"); setConfirmOpen(true); }}
                  >
                    {t.review.modify}
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    icon={<XCircle size={15} />}
                    disabled={submitMut.isPending}
                    onClick={() => { setDecision("rejected"); setConfirmOpen(true); }}
                  >
                    {t.review.reject}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    icon={<RefreshCw size={15} />}
                    disabled={submitMut.isPending}
                    onClick={() => { setDecision("recapture_required"); setConfirmOpen(true); }}
                  >
                    {t.review.recapture}
                  </Button>
                </div>
              </div>
            )}
          </Card>

          {/* Treatment guidance — doctor only */}
          <Card>
            <CardHeader
              title={t.review.guidanceTitle}
              subtitle={t.review.guidanceDesc}
              icon={<ClipboardCheck size={18} />}
              action={
                guidance ? (
                  <Badge variant="success">{t.review.guidanceApproved}</Badge>
                ) : (
                  <Badge variant="neutral">{t.review.guidanceEmpty}</Badge>
                )
              }
            />

            {guidance && (
              <div className="mb-3 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.05] px-3.5 py-2.5 text-[11px] text-emerald-200/90">
                <p className="font-semibold">
                  {t.review.guidanceApproved}: {guidance.approvedByName ?? guidance.doctorName ?? "—"}
                </p>
                <p className="mt-0.5 text-emerald-200/70">
                  {t.review.guidanceApprovedAt}: {formatDate(guidance.approvedAt)}
                </p>
              </div>
            )}

            {!canSaveGuidance ? (
              <div className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <Info size={15} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
                <p className="text-[11px] leading-relaxed text-slate-400">
                  {t.guidance.doctorOnlyNote}
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                <Textarea
                  label={t.review.clinicalAssessment}
                  rows={2}
                  value={gAssessment}
                  onChange={(e) => setGAssessment(e.target.value)}
                />
                <Textarea
                  label={t.review.recommendedNextSteps}
                  rows={2}
                  placeholder={t.review.recommendedNextStepsPlaceholder}
                  value={gNextSteps}
                  onChange={(e) => setGNextSteps(e.target.value)}
                />
                <Textarea
                  label={t.review.followUpInstructions}
                  rows={2}
                  placeholder={t.review.followUpInstructionsPlaceholder}
                  value={gFollowUp}
                  onChange={(e) => setGFollowUp(e.target.value)}
                />
                <Textarea
                  label={t.review.treatmentPlan}
                  rows={2}
                  placeholder={t.review.treatmentPlanPlaceholder}
                  value={gPlan}
                  onChange={(e) => setGPlan(e.target.value)}
                />
                <label className="flex items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={gReferral}
                    onChange={(e) => setGReferral(e.target.checked)}
                    className="h-4 w-4 rounded border-white/20 bg-white/5 accent-[#38d5f5]"
                  />
                  {t.review.referralRecommended}
                </label>
                {gReferral && (
                  <Textarea
                    label={t.review.referralNotes}
                    rows={2}
                    placeholder={t.review.referralNotesPlaceholder}
                    value={gReferralNotes}
                    onChange={(e) => setGReferralNotes(e.target.value)}
                  />
                )}
                <Input
                  label={t.review.followUpDate}
                  type="date"
                  value={gFollowUpDate}
                  onChange={(e) => setGFollowUpDate(e.target.value)}
                />
                <p className="rounded-xl border border-amber-500/20 bg-amber-500/[0.05] px-3 py-2 text-[11px] leading-relaxed text-amber-200/85">
                  {t.review.noPrescription}
                </p>
                <Button size="sm" icon={<Save size={15} />} loading={guidanceMut.isPending} onClick={saveGuidance}>
                  {t.review.saveGuidance}
                </Button>
              </div>
            )}
          </Card>

          {/* Patient info */}
          <Card>
            <CardHeader
              title={t.results.patientInfo}
              icon={<Stethoscope size={18} />}
              action={
                <Link to={`/patients/${screening.patientId}`} className="text-xs font-semibold text-[#7ab4f4] hover:text-[#38d5f5]">
                  {t.common.view}
                </Link>
              }
            />
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.name}</dt>
                <dd className="mt-0.5 font-medium text-white">{patient?.name ?? "—"}</dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.patients.patientIdLabel}</dt>
                <dd className="mt-0.5 font-mono text-xs text-slate-300">{patient?.patientId ?? "—"}</dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.age} / {t.common.gender}</dt>
                <dd className="mt-0.5 text-slate-300">
                  {patient?.age != null ? `${patient.age} ${t.patients.years}` : "—"} · {patient?.gender ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase tracking-wider text-slate-500">{t.common.phone}</dt>
                <dd className="mt-0.5 text-slate-300">{patient?.phone ?? "—"}</dd>
              </div>
            </dl>
          </Card>

          {/* Previous screening history */}
          <Card>
            <CardHeader title={t.review.previousHistory} icon={<History size={18} />} />
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">{t.review.noHistory}</p>
            ) : (
              <ul className="space-y-2">
                {history.map((h: any) => (
                  <li
                    key={h.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="font-mono text-[11px] text-slate-300">{h.screeningId}</p>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {formatDate(h.screeningDate)}
                        {h.classLabel ? ` · ${h.classLabel}` : ""}
                        {h.confidence != null ? ` · ${pct(h.confidence)}` : ""}
                      </p>
                    </div>
                    <Badge variant={reviewBadgeVariant(h.reviewStatus)}>{reviewStatusLabel(t, h.reviewStatus)}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      {/* Decision confirmation modal */}
      <Modal
        open={confirmOpen && !!decision}
        onClose={() => setConfirmOpen(false)}
        title={decision ? decisionLabels[decision] : ""}
        subtitle={decision ? confirmText[decision] : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button
              variant={decision === "rejected" || decision === "recapture_required" ? "danger" : "primary"}
              loading={submitMut.isPending}
              onClick={submitDecision}
            >
              {decision ? decisionLabels[decision] : t.common.confirm}
            </Button>
          </>
        }
      >
        <div className="space-y-3 text-xs leading-relaxed text-slate-300">
          <p>{t.review.aiFindingsDesc}</p>
          {decision === "modified" && (
            <p className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2">
              {t.review.doctorGrade}:{" "}
              <span className="font-semibold text-white">
                {doctorGrade !== "" ? `${labels[Number(doctorGrade)]} (Grade ${doctorGrade})` : "—"}
              </span>
            </p>
          )}
          {decision === "recapture_required" && (
            <p className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2">
              {t.review.recaptureReason}:{" "}
              <span className="font-semibold text-white">{recaptureReason || "—"}</span>
            </p>
          )}
          <p className="text-slate-400">
            {t.review.reviewedBy}: {user?.name} · {formatDate(new Date().toISOString())}
          </p>
        </div>
      </Modal>
    </>
  );
}

/* ------------------------------------------------------------------ */

export default function DoctorReviewPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const screeningId = id ? Number(id) : null;

  if (screeningId && !Number.isNaN(screeningId)) {
    return <ReviewWorkspace screeningId={screeningId} />;
  }
  return <ReviewQueue onOpen={(sid) => navigate(`/doctor-review/${sid}`)} />;
}
