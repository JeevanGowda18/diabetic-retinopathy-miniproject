import React, { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CalendarDays, FileText, History, Mail, MapPin, Pencil, Phone, Plus, ScanEye, Stethoscope, UserRound } from "lucide-react";
import { useI18n, useClassLabels } from "@/i18n/I18nProvider";
import { usePatient, usePatientScreenings, useReports, useUpdatePatient } from "@/hooks/useApi";
import { apiErrorMessage } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { reviewStatusLabel } from "@/utils/reviewStatus";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { PatientForm, type PatientFormValues } from "@/components/patients/PatientForm";
import { formatDate, initials } from "@/utils/format";

export default function PatientDetailPage() {
  const { id } = useParams();
  const patientId = Number(id);
  const { t } = useI18n();
  const labels = useClassLabels();
  const navigate = useNavigate();
  const toast = useToast();

  const { data: patient, isLoading, isError } = usePatient(patientId);
  const { data: history, isLoading: historyLoading } = usePatientScreenings(patientId);
  const { data: reports } = useReports({ patientId });
  const updateMut = useUpdatePatient();

  const [editOpen, setEditOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  if (isLoading) return <PageLoader text={t.common.loading} />;
  if (isError || !patient) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" icon={<ArrowLeft size={16} />} onClick={() => navigate("/patients")}>
          {t.nav.patients}
        </Button>
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">{t.patients.notFound}</div>
      </div>
    );
  }

  const screenings = history?.items ?? [];
  const lastScreening = screenings[0];
  const reportsCount = reports?.total ?? reports?.items?.length ?? 0;

  const submitEdit = async (values: PatientFormValues) => {
    setFormError(null);
    try {
      await updateMut.mutateAsync({
        id: patient.id,
        data: {
          name: values.name.trim(),
          age: values.age ? Number(values.age) : null,
          gender: values.gender || null,
          phone: values.phone || null,
          email: values.email || null,
          address: values.address || null,
          doctorId: values.doctorId ? Number(values.doctorId) : null,
        },
      });
      toast.success(t.toasts.patientUpdated);
      setEditOpen(false);
    } catch (err) {
      setFormError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  return (
    <div>
      <button
        onClick={() => navigate("/patients")}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white"
      >
        <ArrowLeft size={14} /> {t.nav.patients}
      </button>

      <PageHeader
        title={patient.name}
        subtitle={`${patient.patientId} · ${t.patientDetail.title}`}
        icon={<UserRound size={22} />}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<Pencil size={15} />} onClick={() => setEditOpen(true)}>
              {t.patientDetail.editPatient}
            </Button>
            <Button variant="secondary" size="sm" icon={<History size={15} />} onClick={() => navigate(`/patients/${patient.id}/history`)}>
              {t.history.openHistory}
            </Button>
            <Button size="sm" icon={<Plus size={15} />} onClick={() => navigate(`/screenings/new?patientId=${patient.id}`)}>
              {t.patientDetail.startScreening}
            </Button>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title={t.patientDetail.info} icon={<UserRound size={18} />} />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex items-start gap-3">
              <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#264b79] to-[#4f8cdb] text-lg font-bold text-white">
                {initials(patient.name)}
              </span>
              <div>
                <p className="text-base font-semibold text-white">{patient.name}</p>
                <p className="text-xs text-slate-500">{patient.patientId}</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {patient.gender && <Badge variant="info">{patient.gender}</Badge>}
                  {patient.age != null && <Badge variant="neutral">{patient.age} {t.patients.years}</Badge>}
                </div>
              </div>
            </div>

            <div className="space-y-2.5 text-sm">
              <p className="flex items-center gap-2 text-slate-300">
                <Phone size={14} className="text-slate-500" /> {patient.phone ?? "—"}
              </p>
              <p className="flex items-center gap-2 text-slate-300">
                <Mail size={14} className="text-slate-500" /> {patient.email ?? "—"}
              </p>
              <p className="flex items-start gap-2 text-slate-300">
                <MapPin size={14} className="mt-0.5 shrink-0 text-slate-500" /> {patient.address ?? "—"}
              </p>
              <p className="flex items-center gap-2 text-slate-300">
                <Stethoscope size={14} className="text-slate-500" />
                {t.patientDetail.assignedDoctor}: {patient.doctorId ? `#${patient.doctorId}` : t.patientDetail.unassigned}
              </p>
              <p className="flex items-center gap-2 text-xs text-slate-500">
                <CalendarDays size={13} /> {t.patientDetail.registeredOn}: {formatDate(patient.createdAt, false)}
              </p>
            </div>
          </div>
        </Card>

        <div className="grid grid-cols-3 gap-3 lg:grid-cols-1">
          <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-4">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{t.patientDetail.totalScreenings}</p>
            <p className="mt-1 text-2xl font-bold text-white">{screenings.length}</p>
          </div>
          <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-4">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{t.patientDetail.lastVisit}</p>
            <p className="mt-1 text-sm font-semibold text-white">{lastScreening ? formatDate(lastScreening.screeningDate, false) : t.patients.never}</p>
          </div>
          <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-4">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{t.patientDetail.reportsCount}</p>
            <p className="mt-1 text-2xl font-bold text-white">{reportsCount}</p>
          </div>
        </div>
      </div>

      <Card className="mt-4" pad="p-0">
        <div className="flex items-center justify-between px-5 pt-5">
          <h3 className="flex items-center gap-2 text-base font-semibold text-white">
            <ScanEye size={17} className="text-[#7ab4f4]" /> {t.patientDetail.screeningHistory}
          </h3>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="ghost" icon={<History size={14} />} onClick={() => navigate(`/patients/${patient.id}/history`)}>
              {t.history.openHistory}
            </Button>
            <Button size="sm" variant="secondary" icon={<Plus size={14} />} onClick={() => navigate(`/screenings/new?patientId=${patient.id}`)}>
              {t.patients.newScreening}
            </Button>
          </div>
        </div>

        {historyLoading ? (
          <div className="p-6"><PageLoader /></div>
        ) : screenings.length === 0 ? (
          <div className="p-5">
            <EmptyState
              icon={ScanEye}
              title={t.patientDetail.noScreenings}
              action={<Button size="sm" icon={<Plus size={15} />} onClick={() => navigate(`/screenings/new?patientId=${patient.id}`)}>{t.patientDetail.startScreening}</Button>}
            />
          </div>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="drv-table">
              <thead>
                <tr>
                  <th>{t.common.date}</th>
                  <th>{t.nav.screenings}</th>
                  <th>{t.results.aiPrediction}</th>
                  <th>{t.results.reviewStatus}</th>
                  <th className="text-right">{t.common.actions}</th>
                </tr>
              </thead>
              <tbody>
                {screenings.map((s: any) => (
                  <tr key={s.id}>
                    <td className="whitespace-nowrap text-xs text-slate-400">{formatDate(s.screeningDate)}</td>
                    <td className="font-mono text-xs text-slate-300">{s.screeningId}</td>
                    <td>
                      {s.prediction ? (
                        <Badge variant={s.prediction.predictedClass === 0 ? "success" : s.prediction.predictedClass >= 3 ? "danger" : "warning"}>
                          {labels[s.prediction.predictedClass] ?? s.prediction.classLabel}
                        </Badge>
                      ) : (
                        <span className="text-xs text-slate-500">—</span>
                      )}
                    </td>
                    <td>
                      <Badge variant={reviewBadgeVariant(s.reviewStatus)}>
                        {reviewStatusLabel(t, s.reviewStatus)}
                      </Badge>
                    </td>
                    <td className="text-right">
                      <Link to={`/screenings/${s.id}`} className="inline-flex items-center gap-1 text-xs font-semibold text-[#7ab4f4] hover:text-[#38d5f5]">
                        {t.common.view} <FileText size={13} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal open={editOpen} onClose={() => setEditOpen(false)} title={t.patients.editTitle} size="lg">
        {formError && <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200">{formError}</div>}
        <PatientForm
          initial={{
            name: patient.name ?? "",
            age: patient.age != null ? String(patient.age) : "",
            gender: patient.gender ?? "",
            phone: patient.phone ?? "",
            email: patient.email ?? "",
            address: patient.address ?? "",
            doctorId: patient.doctorId != null ? String(patient.doctorId) : "",
          }}
          submitting={updateMut.isPending}
          submitLabel={t.common.save}
          onSubmit={submitEdit}
          onCancel={() => setEditOpen(false)}
        />
      </Modal>
    </div>
  );
}
