import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Plus, Search, Trash2, UserRound, Users } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n } from "@/i18n/I18nProvider";
import { useCreatePatient, useDeletePatient, usePatients, useUpdatePatient } from "@/hooks/useApi";
import { apiErrorMessage } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { Modal } from "@/components/ui/Modal";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageLoader } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { PatientForm, emptyPatientForm, type PatientFormValues } from "@/components/patients/PatientForm";
import { formatDate, initials } from "@/utils/format";

export default function PatientsPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();

  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [gender, setGender] = useState("");
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(params.get("new") === "1");
  const [editing, setEditing] = useState<any | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<any | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    const id = window.setTimeout(() => {
      setDebounced(search);
      setPage(1);
    }, 300);
    return () => window.clearTimeout(id);
  }, [search]);

  useEffect(() => {
    if (params.get("new") === "1") {
      setFormOpen(true);
      params.delete("new");
      setParams(params, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const query = useMemo(
    () => ({ search: debounced || undefined, gender: gender || undefined, page, perPage: 12 }),
    [debounced, gender, page],
  );

  const { data, isLoading, isError } = usePatients(query);
  const createMut = useCreatePatient();
  const updateMut = useUpdatePatient();
  const deleteMut = useDeletePatient();

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const pages = data?.pages ?? 1;

  const openCreate = () => {
    setEditing(null);
    setFormError(null);
    setFormOpen(true);
  };

  const openEdit = (p: any) => {
    setEditing(p);
    setFormError(null);
    setFormOpen(true);
  };

  const submitForm = async (values: PatientFormValues) => {
    setFormError(null);
    const payload: any = {
      name: values.name.trim(),
      age: values.age ? Number(values.age) : null,
      gender: values.gender || null,
      phone: values.phone || null,
      email: values.email || null,
      address: values.address || null,
      doctorId: values.doctorId ? Number(values.doctorId) : null,
    };
    try {
      if (editing) {
        await updateMut.mutateAsync({ id: editing.id, data: payload });
        toast.success(t.toasts.patientUpdated);
      } else {
        await createMut.mutateAsync(payload);
        toast.success(t.toasts.patientCreated);
      }
      setFormOpen(false);
      setEditing(null);
    } catch (err) {
      setFormError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteMut.mutateAsync(deleteTarget.id);
      toast.success(t.toasts.deleted);
      setDeleteTarget(null);
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const initial: Partial<PatientFormValues> = editing
    ? {
        name: editing.name ?? "",
        age: editing.age != null ? String(editing.age) : "",
        gender: editing.gender ?? "",
        phone: editing.phone ?? "",
        email: editing.email ?? "",
        address: editing.address ?? "",
        doctorId: editing.doctorId != null ? String(editing.doctorId) : "",
      }
    : emptyPatientForm;

  return (
    <div>
      <PageHeader
        title={t.patients.title}
        subtitle={t.patients.subtitle}
        icon={<Users size={22} />}
        actions={
          <Button icon={<Plus size={16} />} onClick={openCreate}>
            {t.patients.register}
          </Button>
        }
      />

      <Card pad="p-4" className="mb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="flex-1">
            <Input
              leftIcon={<Search size={16} />}
              placeholder={t.patients.searchPlaceholder}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label={t.nav.search}
            />
          </div>
          <div className="sm:w-48">
            <Select value={gender} onChange={(e) => { setGender(e.target.value); setPage(1); }} aria-label={t.patients.gender}>
              <option value="">{t.patients.allGenders}</option>
              <option value="Male">{t.patients.male}</option>
              <option value="Female">{t.patients.female}</option>
              <option value="Other">{t.patients.other}</option>
            </Select>
          </div>
          <div className="text-xs text-slate-500 sm:ml-2">
            {t.common.total}: <span className="font-semibold text-slate-200">{total}</span>
          </div>
        </div>
      </Card>

      {isLoading ? (
        <PageLoader text={t.common.loading} />
      ) : isError ? (
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">{t.errors.loadFailed}</div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={UserRound}
          title={debounced ? t.common.noResults : t.patients.empty}
          description={debounced ? undefined : t.patients.emptyDesc}
          action={!debounced ? <Button icon={<Plus size={16} />} onClick={openCreate}>{t.patients.register}</Button> : undefined}
        />
      ) : (
        <Card pad="p-0" className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="drv-table">
              <thead>
                <tr>
                  <th>{t.common.patient}</th>
                  <th>{t.common.age} / {t.common.gender}</th>
                  <th>{t.common.phone}</th>
                  <th>{t.patients.screenings}</th>
                  <th>{t.patientDetail.registeredOn}</th>
                  <th className="text-right">{t.common.actions}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p: any) => (
                  <tr key={p.id}>
                    <td>
                      <Link to={`/patients/${p.id}`} className="flex items-center gap-2.5 group">
                        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#264b79]/40 text-[11px] font-bold text-[#9ec1ea]">
                          {initials(p.name)}
                        </span>
                        <span>
                          <span className="block font-medium text-white group-hover:text-[#7ab4f4]">{p.name}</span>
                          <span className="block text-[11px] text-slate-500">{p.patientId}</span>
                        </span>
                      </Link>
                    </td>
                    <td className="text-xs text-slate-400">
                      {p.age != null ? `${p.age} ${t.patients.years}` : "—"} · {p.gender ?? "—"}
                    </td>
                    <td className="text-xs text-slate-400">{p.phone ?? "—"}</td>
                    <td>
                      <Badge variant={p.screeningsCount ? "info" : "neutral"}>{p.screeningsCount ?? 0}</Badge>
                    </td>
                    <td className="whitespace-nowrap text-xs text-slate-500">{formatDate(p.createdAt, false)}</td>
                    <td>
                      <div className="flex items-center justify-end gap-1.5">
                        <Button size="sm" variant="ghost" onClick={() => navigate(`/patients/${p.id}`)}>
                          {t.common.view}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => openEdit(p)}>
                          {t.common.edit}
                        </Button>
                        {user?.role === "admin" && (
                          <button
                            onClick={() => setDeleteTarget(p)}
                            className="rounded-lg p-2 text-slate-500 transition hover:bg-rose-500/10 hover:text-rose-300"
                            aria-label={t.common.delete}
                          >
                            <Trash2 size={15} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {pages > 1 && (
            <div className="flex items-center justify-between border-t border-white/[0.06] px-4 py-3">
              <p className="text-xs text-slate-500">
                {t.common.page} {page} / {pages}
              </p>
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
                  {t.common.previous}
                </Button>
                <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage((p) => Math.min(pages, p + 1))}>
                  {t.common.next}
                </Button>
              </div>
            </div>
          )}
        </Card>
      )}

      <Modal
        open={formOpen}
        onClose={() => { setFormOpen(false); setEditing(null); }}
        title={editing ? t.patients.editTitle : t.patients.registerTitle}
        subtitle={t.patients.registerSubtitle}
        size="lg"
      >
        {formError && (
          <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200" role="alert">
            {formError}
          </div>
        )}
        <PatientForm
          initial={initial}
          submitting={createMut.isPending || updateMut.isPending}
          submitLabel={editing ? t.common.save : t.patients.register}
          onSubmit={submitForm}
          onCancel={() => { setFormOpen(false); setEditing(null); }}
        />
      </Modal>

      <Modal
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title={t.patients.deleteTitle}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleteTarget(null)}>{t.common.cancel}</Button>
            <Button variant="danger" loading={deleteMut.isPending} onClick={confirmDelete}>{t.common.delete}</Button>
          </>
        }
      >
        <p className="text-sm text-slate-300">{t.patients.deleteText}</p>
        {deleteTarget && <p className="mt-3 rounded-lg bg-white/[0.04] px-3 py-2 text-sm font-medium text-white">{deleteTarget.name} · {deleteTarget.patientId}</p>}
      </Modal>
    </div>
  );
}
