import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  BookOpen,
  Camera,
  CheckCircle2,
  ClipboardList,
  Eye,
  HeartHandshake,
  Info,
  Save,
  ShieldCheck,
  Stethoscope,
  UserCheck,
} from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n } from "@/i18n/I18nProvider";
import {
  useGuidanceContent,
  useGuidanceRecord,
  useSaveGuidanceRecord,
  useScreenings,
  useScreeningGuidance,
} from "@/hooks/useApi";
import { apiErrorMessage } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { Select } from "@/components/ui/Select";
import { useToast } from "@/components/ui/Toast";
import { reviewStatusLabel } from "@/utils/reviewStatus";
import { formatDate } from "@/utils/format";

/**
 * Section 10 — patient education and staff-assisted screening guidance.
 *
 * The module has three clearly separated phases:
 *   A. Before the screening  (patient preparation)
 *   B. During the screening (staff guide + explanation record)
 *   C. After the screening   (patient-friendly, status-based guidance)
 *
 * Staff instructions and doctor-only clinical decisions never mix: the
 * checklist records what was explained, while the clinical wording comes
 * only from the doctor's approved guidance.
 */

const URGENCY_STYLE: Record<string, string> = {
  routine: "border-emerald-500/25 bg-emerald-500/[0.07] text-emerald-200",
  soon: "border-amber-500/25 bg-amber-500/[0.06] text-amber-200",
  urgent: "border-rose-500/30 bg-rose-500/[0.08] text-rose-200",
};

function ScreeningPicker({ value, onChange }: { value: number | null; onChange: (id: number) => void }) {
  const { t } = useI18n();
  const { data, isLoading } = useScreenings();
  const items: any[] = data?.items ?? [];

  if (isLoading) return <PageLoader text={t.common.loading} />;

  return (
    <Select
      label={t.guidance.selectScreening}
      value={value ?? ""}
      onChange={(e) => onChange(Number(e.target.value))}
    >
      <option value="">— {t.guidance.selectScreening} —</option>
      {items.map((s) => (
        <option key={s.id} value={s.id}>
          {s.screeningId} · {s.patientName ?? s.patientCode ?? "—"} · {formatDate(s.screeningDate)}
        </option>
      ))}
    </Select>
  );
}

function PreparationPhase() {
  const { t } = useI18n();
  const { data, isLoading } = useGuidanceContent();
  const points: any[] = data?.preparation?.points ?? [];

  return (
    <Card>
      <CardHeader
        title={t.guidance.beforeTitle}
        subtitle={data?.preparation?.intro ?? t.guidance.beforeDesc}
        icon={<BookOpen size={18} />}
      />
      {isLoading ? (
        <p className="text-xs text-slate-500">{t.common.loading}</p>
      ) : (
        <ol className="space-y-2.5">
          {points.map((p, i) => (
            <li
              key={p.id ?? i}
              className="flex gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3"
            >
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-[#264b79]/50 text-[11px] font-bold text-[#9ec1ea]">
                {i + 1}
              </span>
              <div>
                <p className="text-sm font-semibold text-white">{p.title}</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">{p.body}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

function ProcedurePhase() {
  const { t } = useI18n();
  const { data, isLoading } = useGuidanceContent();
  const steps: any[] = data?.procedure?.steps ?? [];

  return (
    <Card>
      <CardHeader
        title={t.guidance.duringTitle}
        subtitle={data?.procedure?.intro ?? t.guidance.duringDesc}
        icon={<Camera size={18} />}
      />
      {isLoading ? (
        <p className="text-xs text-slate-500">{t.common.loading}</p>
      ) : (
        <ol className="grid gap-2.5 md:grid-cols-2">
          {steps.map((s, i) => (
            <li
              key={s.id ?? i}
              className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3"
            >
              <p className="flex items-center gap-2 text-sm font-semibold text-white">
                <span className="flex h-5 w-5 items-center justify-center rounded-md bg-[#264b79]/50 text-[10px] font-bold text-[#9ec1ea]">
                  {i + 1}
                </span>
                {s.title}
              </p>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{s.body}</p>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

function StaffRecord({ screeningId }: { screeningId: number }) {
  const { t } = useI18n();
  const { user } = useAuth();
  const toast = useToast();
  const { data, isLoading } = useGuidanceRecord(screeningId);
  const saveMut = useSaveGuidanceRecord();

  const [pre, setPre] = useState(false);
  const [procedure, setProcedure] = useState(false);
  const [post, setPost] = useState(false);
  const [ack, setAck] = useState(false);
  const [ackNote, setAckNote] = useState("");
  const [language, setLanguage] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  const record = data?.record ?? null;

  useEffect(() => {
    if (!record) return;
    setPre(!!record.preScreeningExplained);
    setProcedure(!!record.procedureExplained);
    setPost(!!record.postScreeningExplained);
    setAck(!!record.patientAcknowledged);
    setAckNote(record.patientAcknowledgementNote ?? "");
    setLanguage(record.languageExplained ?? "");
    setNotes(record.notes ?? "");
  }, [record]);

  const canRecord = user?.role === "staff" || user?.role === "admin";

  const save = async () => {
    setError(null);
    try {
      await saveMut.mutateAsync({
        id: screeningId,
        data: {
          preScreeningExplained: pre,
          procedureExplained: procedure,
          postScreeningExplained: post,
          patientAcknowledged: ack,
          patientAcknowledgementNote: ackNote || null,
          languageExplained: language || null,
          notes: notes || null,
        },
      });
      toast.success(t.guidance.recordSaved);
    } catch (err) {
      setError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const checkbox = (checked: boolean, onChange: (v: boolean) => void, label: string, id: string) => (
    <label
      htmlFor={id}
      className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3 text-xs text-slate-300 transition hover:bg-white/[0.04]"
    >
      <input
        id={id}
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        disabled={!canRecord}
        className="mt-0.5 h-4 w-4 shrink-0 rounded border-white/20 bg-white/5 accent-[#38d5f5] disabled:opacity-50"
      />
      <span className="leading-relaxed">{label}</span>
    </label>
  );

  return (
    <Card>
      <CardHeader
        title={t.guidance.checklistTitle}
        subtitle={t.guidance.checklistDesc}
        icon={<ClipboardList size={18} />}
        action={
          record ? (
            <Badge variant="success">
              {t.guidance.recordSavedBy}: {record.staffName ?? `#${record.staffId}`}
            </Badge>
          ) : (
            <Badge variant="neutral">{t.guidance.noRecord}</Badge>
          )
        }
      />

      {record && (
        <p className="mb-3 text-[11px] text-slate-500">
          {t.guidance.recordSavedAt}: {formatDate(record.updatedAt ?? record.createdAt)}
        </p>
      )}

      {!canRecord && (
        <div className="mb-3 flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
          <Info size={15} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
          <p className="text-[11px] leading-relaxed text-slate-400">{t.guidance.staffOnly}</p>
        </div>
      )}

      <div className="space-y-2.5">
        {checkbox(pre, setPre, t.guidance.preExplained, "chk-pre")}
        {checkbox(procedure, setProcedure, t.guidance.procedureExplained, "chk-proc")}
        {checkbox(post, setPost, t.guidance.postExplained, "chk-post")}
        {checkbox(ack, setAck, t.guidance.patientAcknowledged, "chk-ack")}

        {ack && (
          <Input
            label={t.guidance.acknowledgementNote}
            value={ackNote}
            onChange={(e) => setAckNote(e.target.value)}
            placeholder={t.guidance.acknowledgementNoteHint}
            disabled={!canRecord}
          />
        )}

        <Input
          label={t.guidance.languageExplained}
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          placeholder="en / hi / kn"
          disabled={!canRecord}
        />

        <Textarea
          label={t.guidance.staffNotes}
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder={t.guidance.staffNotesPlaceholder}
          disabled={!canRecord}
        />

        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200" role="alert">
            {error}
          </div>
        )}

        {canRecord && (
          <Button size="sm" icon={<Save size={15} />} loading={saveMut.isPending} onClick={save}>
            {t.guidance.saveRecord}
          </Button>
        )}
      </div>
    </Card>
  );
}

function OutcomePhase({ screeningId }: { screeningId: number }) {
  const { t } = useI18n();
  const { data, isLoading, isError, error } = useScreeningGuidance(screeningId);

  if (isLoading) return <PageLoader text={t.common.loading} />;
  if (isError || !data) {
    return (
      <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">
        {apiErrorMessage(error, t.errors.loadFailed)}
      </div>
    );
  }

  const outcome = data.outcome;
  const urgency = outcome.urgency ?? "routine";
  const urgencyLabel =
    urgency === "urgent"
      ? t.guidance.urgencyUrgent
      : urgency === "soon"
        ? t.guidance.urgencySoon
        : t.guidance.urgencyRoutine;

  return (
    <Card>
      <CardHeader
        title={t.guidance.afterTitle}
        subtitle={t.guidance.afterDesc}
        icon={<HeartHandshake size={18} />}
        action={<Badge variant={reviewBadgeVariant(data.reviewStatus)}>{reviewStatusLabel(t, data.reviewStatus)}</Badge>}
      />

      {/* What the result means */}
      <div className={`rounded-2xl border px-4 py-3.5 ${URGENCY_STYLE[urgency] ?? URGENCY_STYLE.routine}`}>
        <p className="text-sm font-semibold">{outcome.headline}</p>
        <p className="mt-1.5 text-xs leading-relaxed opacity-90">{outcome.meaning}</p>
        <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-black/20 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider">
          <AlertTriangle size={11} /> {urgencyLabel}
        </p>
      </div>

      {/* Why a doctor must verify */}
      <div className="mt-3 flex items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
        <Stethoscope size={15} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
        <div>
          <p className="text-xs font-semibold text-white">{t.guidance.whyVerify}</p>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">{outcome.whyDoctorVerification}</p>
        </div>
      </div>

      {/* Next steps */}
      <div className="mt-3">
        <p className="mb-2 text-xs font-semibold text-slate-300">{t.guidance.nextSteps}</p>
        <ul className="space-y-1.5">
          {(outcome.nextSteps ?? []).map((step: string, i: number) => (
            <li key={i} className="flex gap-2 text-xs leading-relaxed text-slate-300">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#38d5f5]" />
              {step}
            </li>
          ))}
        </ul>
      </div>

      {/* Doctor-entered guidance — only shown when it actually exists */}
      {!outcome.doctorGuidanceRecorded && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-500/20 bg-amber-500/[0.05] px-3.5 py-2.5">
          <Info size={14} className="mt-0.5 shrink-0 text-amber-300" />
          <p className="text-[11px] leading-relaxed text-amber-200/90">{t.guidance.noDoctorAdviceYet}</p>
        </div>
      )}

      {/* Not a diagnosis */}
      <div className="mt-3 rounded-xl border border-rose-500/20 bg-rose-500/[0.05] px-3.5 py-2.5 text-[11px] leading-relaxed text-rose-200/85">
        {outcome.notADiagnosis ?? t.guidance.notADiagnosis}
      </div>

      {/* Warning signs */}
      <div className="mt-3 rounded-xl border border-amber-500/25 bg-amber-500/[0.06] px-3.5 py-3">
        <p className="flex items-center gap-2 text-xs font-semibold text-amber-200">
          <AlertTriangle size={14} /> {outcome.warningSignsTitle ?? t.guidance.warningSignsTitle}
        </p>
        <ul className="mt-2 space-y-1">
          {(outcome.warningSigns ?? []).map((w: string, i: number) => (
            <li key={i} className="text-[11px] leading-relaxed text-amber-100/90">
              • {w}
            </li>
          ))}
        </ul>
      </div>
    </Card>
  );
}

export default function PatientGuidancePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { t } = useI18n();
  const screeningId = id ? Number(id) : null;

  const [selected, setSelected] = useState<number | null>(screeningId);
  useEffect(() => {
    if (screeningId && !Number.isNaN(screeningId)) setSelected(screeningId);
  }, [screeningId]);

  const handleSelect = (sid: number) => {
    setSelected(sid || null);
    if (sid) navigate(`/patient-guidance/${sid}`, { replace: true });
  };

  const tabs = useMemo(
    () => [
      { key: "before", label: t.guidance.beforeTitle, icon: <BookOpen size={16} /> },
      { key: "during", label: t.guidance.duringTitle, icon: <Camera size={16} /> },
      { key: "after", label: t.guidance.afterTitle, icon: <HeartHandshake size={16} /> },
    ],
    [t],
  );
  const [tab, setTab] = useState("before");

  return (
    <>
      <PageHeader
        title={t.guidance.title}
        subtitle={t.guidance.subtitle}
        icon={<ClipboardList size={22} />}
      />

      <div className="mb-4 grid gap-3 md:grid-cols-2">
        <ScreeningPicker value={selected} onChange={handleSelect} />
        {selected && (
          <div className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
            <UserCheck size={15} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
            <p className="text-[11px] leading-relaxed text-slate-400">{t.guidance.staffOnly}</p>
          </div>
        )}
      </div>

      {/* Phase tabs */}
      <div className="mb-4 flex flex-wrap gap-2">
        {tabs.map((x) => (
          <button
            key={x.key}
            onClick={() => setTab(x.key)}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              tab === x.key
                ? "border-[#4f8cdb]/50 bg-[#264b79]/50 text-white"
                : "border-white/10 bg-white/[0.03] text-slate-400 hover:text-slate-200"
            }`}
          >
            {x.icon}
            {x.label}
          </button>
        ))}
      </div>

      <div className="space-y-4">
        {tab === "before" && <PreparationPhase />}

        {tab === "during" && (
          <>
            <ProcedurePhase />
            {selected ? (
              <StaffRecord screeningId={selected} />
            ) : (
              <EmptyState
                icon={Eye}
                title={t.guidance.selectScreening}
                description={t.guidance.checklistDesc}
              />
            )}
          </>
        )}

        {tab === "after" && (
          selected ? (
            <OutcomePhase screeningId={selected} />
          ) : (
            <EmptyState
              icon={HeartHandshake}
              title={t.guidance.selectScreening}
              description={t.guidance.afterDesc}
            />
          )
        )}
      </div>

      {/* Guardrail note */}
      <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-white/[0.06] bg-white/[0.02] px-4 py-3">
        <ShieldCheck size={16} className="mt-0.5 shrink-0 text-emerald-400" />
        <p className="text-[11px] leading-relaxed text-slate-400">{t.guidance.doctorOnlyNote}</p>
      </div>
    </>
  );
}
