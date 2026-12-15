import React, { useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Database,
  Mail,
  Plus,
  Power,
  RefreshCw,
  ShieldCheck,
  UserCog,
} from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n } from "@/i18n/I18nProvider";
import {
  useActivity,
  useAdminHealth,
  useAdminSettings,
  useAdminUsers,
  useCreateUser,
  useDeactivateUser,
  useModelInfo,
  useUpdateUser,
} from "@/hooks/useApi";
import { apiErrorMessage } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { Modal } from "@/components/ui/Modal";
import { PageLoader } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { formatDate, initials } from "@/utils/format";

type Tab = "users" | "activity" | "system";

export default function AdminPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>("users");

  const usersQ = useAdminUsers();
  const activityQ = useActivity();
  const modelQ = useModelInfo();
  const settingsQ = useAdminSettings();
  const healthQ = useAdminHealth();

  const createMut = useCreateUser();
  const updateMut = useUpdateUser();
  const deactivateMut = useDeactivateUser();

  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", role: "staff", password: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [deactivateTarget, setDeactivateTarget] = useState<any | null>(null);

  const users = usersQ.data?.items ?? [];
  const activity = activityQ.data?.items ?? [];
  const model = modelQ.data ?? {};
  const settings = settingsQ.data ?? {};
  const health = healthQ.data ?? {};

  const createUser = async () => {
    setFormError(null);
    if (!form.name.trim() || !form.email.trim() || !form.password) {
      setFormError(t.errors.required);
      return;
    }
    try {
      await createMut.mutateAsync(form);
      toast.success(t.toasts.userCreated);
      setAddOpen(false);
      setForm({ name: "", email: "", role: "staff", password: "" });
    } catch (err) {
      setFormError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const changeRole = async (id: number, role: string) => {
    try {
      await updateMut.mutateAsync({ id, data: { role } });
      toast.success(t.admin.updated);
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const confirmDeactivate = async () => {
    if (!deactivateTarget) return;
    try {
      await deactivateMut.mutateAsync(deactivateTarget.id);
      toast.success(t.admin.updated);
      setDeactivateTarget(null);
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const roleVariant = (role: string) => (role === "admin" ? "violet" : role === "doctor" ? "info" : "success");

  return (
    <div>
      <PageHeader
        title={t.admin.title}
        subtitle={t.admin.subtitle}
        icon={<ShieldCheck size={22} />}
        actions={
          <Button icon={<Plus size={16} />} onClick={() => { setFormError(null); setAddOpen(true); }}>
            {t.admin.addUser}
          </Button>
        }
      />

      <div className="mb-4 flex flex-wrap gap-2">
        {([
          { id: "users", label: t.admin.tabUsers, icon: UserCog },
          { id: "activity", label: t.admin.tabActivity, icon: Activity },
          { id: "system", label: t.admin.tabSystem, icon: Database },
        ] as { id: Tab; label: string; icon: any }[]).map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              tab === item.id
                ? "border-[#4f8cdb]/40 bg-[#264b79]/30 text-white"
                : "border-white/10 bg-white/[0.02] text-slate-400 hover:text-white"
            }`}
          >
            <item.icon size={15} /> {item.label}
          </button>
        ))}
      </div>

      {tab === "users" && (
        <Card pad="p-0" className="overflow-hidden">
          {usersQ.isLoading ? (
            <div className="p-6"><PageLoader /></div>
          ) : (
            <div className="overflow-x-auto">
              <table className="drv-table">
                <thead>
                  <tr>
                    <th>{t.admin.name}</th>
                    <th>{t.admin.email}</th>
                    <th>{t.admin.role}</th>
                    <th>{t.admin.active}</th>
                    <th>{t.admin.lastLogin}</th>
                    <th className="text-right">{t.common.actions}</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u: any) => (
                    <tr key={u.id}>
                      <td>
                        <div className="flex items-center gap-2.5">
                          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#264b79]/40 text-[10px] font-bold text-[#9ec1ea]">
                            {initials(u.name)}
                          </span>
                          <span className="whitespace-nowrap text-sm text-white">{u.name}{u.id === user?.id ? " (you)" : ""}</span>
                        </div>
                      </td>
                      <td className="whitespace-nowrap text-xs text-slate-400">{u.email ?? "—"}</td>
                      <td>
                        <Select
                          value={u.role}
                          onChange={(e) => changeRole(u.id, e.target.value)}
                          className="!w-auto !px-2.5 !py-1.5 !text-xs"
                          disabled={u.id === user?.id}
                        >
                          <option value="admin">{t.roles.admin}</option>
                          <option value="doctor">{t.roles.doctor}</option>
                          <option value="staff">{t.roles.staff}</option>
                        </Select>
                      </td>
                      <td>
                        <Badge variant={u.is_active ? "success" : "neutral"}>{u.is_active ? t.admin.active : t.admin.inactive}</Badge>
                      </td>
                      <td className="whitespace-nowrap text-xs text-slate-500">{u.lastLoginAt ? formatDate(u.lastLoginAt) : "—"}</td>
                      <td className="text-right">
                        <Button
                          size="sm"
                          variant="ghost"
                          icon={<Power size={14} />}
                          disabled={!u.is_active || u.id === user?.id}
                          onClick={() => setDeactivateTarget(u)}
                        >
                          {t.admin.deactivate}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === "activity" && (
        <Card pad="p-0" className="overflow-hidden">
          <div className="flex items-center justify-between px-5 pt-5">
            <h3 className="text-base font-semibold text-white">{t.admin.activityTitle}</h3>
            <Button size="sm" variant="ghost" icon={<RefreshCw size={14} />} onClick={() => activityQ.refetch()}>{t.common.refresh}</Button>
          </div>
          {activityQ.isLoading ? (
            <div className="p-6"><PageLoader /></div>
          ) : activity.length === 0 ? (
            <p className="p-5 text-xs text-slate-500">{t.admin.noActivity}</p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <table className="drv-table">
                <thead>
                  <tr>
                    <th>{t.admin.when}</th>
                    <th>{t.admin.action}</th>
                    <th>{t.admin.actor}</th>
                    <th>{t.admin.target}</th>
                    <th>{t.common.info}</th>
                  </tr>
                </thead>
                <tbody>
                  {activity.map((a: any) => (
                    <tr key={a.id}>
                      <td className="whitespace-nowrap text-xs text-slate-500">{formatDate(a.createdAt)}</td>
                      <td className="text-xs font-medium text-slate-200">{a.action}</td>
                      <td className="text-xs text-slate-400">{a.actorRole} #{a.actorId}</td>
                      <td className="font-mono text-[11px] text-slate-500">{a.targetId ?? "—"}</td>
                      <td className="text-xs text-slate-500">{a.details ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === "system" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title={t.admin.healthTitle} icon={<Activity size={18} />} />
            <div className="space-y-2.5">
              <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <span className="flex items-center gap-2 text-sm text-slate-300"><Database size={15} className="text-slate-500" /> {t.admin.database}</span>
                <Badge variant={health?.checks?.database === "ok" ? "success" : "danger"}>{health?.checks?.database === "ok" ? t.admin.healthy : t.admin.degraded}</Badge>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <span className="flex items-center gap-2 text-sm text-slate-300"><CheckCircle2 size={15} className="text-slate-500" /> {t.admin.aiModel}</span>
                <Badge variant={health?.checks?.ai_model === "ok" ? "success" : "danger"}>
                  {health?.checks?.ai_model === "ok" ? t.admin.healthy : t.admin.missingCheckpoint}
                </Badge>
              </div>
              {health?.checks?.ai_model !== "ok" && (
                <div className="flex items-start gap-2 rounded-xl border border-amber-500/25 bg-amber-500/[0.06] px-3.5 py-3 text-[11px] leading-relaxed text-amber-200/85">
                  <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                  {t.errors.modelMissing}
                </div>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title={t.admin.modelTitle} icon={<Database size={18} />} />
            <dl className="space-y-2 text-xs">
              {[
                [t.admin.modelArch, model.architecture ?? "—"],
                [t.admin.inputSize, model.inputSize ? `${model.inputSize} × ${model.inputSize}` : "—"],
                [t.admin.classes, model.numClasses ?? 5],
                [t.admin.device, model.device ?? "cpu"],
                [t.admin.checkpoint, model.checkpointExists ? t.admin.checkpointYes : t.admin.checkpointNo],
              ].map(([k, v]: any) => (
                <div key={k} className="flex items-center justify-between gap-3 rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2">
                  <dt className="text-slate-500">{k}</dt>
                  <dd className={`text-right font-medium ${k === t.admin.checkpoint ? (model.checkpointExists ? "text-emerald-300" : "text-rose-300") : "text-slate-200"}`}>{String(v)}</dd>
                </div>
              ))}
            </dl>
            {Array.isArray(model.classes) && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {model.classes.map((c: any) => (
                  <Badge key={c.id ?? c.label ?? c} variant="neutral">{c.label ?? c.name ?? String(c)}</Badge>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title={t.admin.mailTitle} icon={<Mail size={18} />} />
            <dl className="space-y-2 text-xs">
              <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2">
                <dt className="text-slate-500">{t.admin.mailServer}</dt>
                <dd className="font-medium text-slate-200">{settings.mailServer ?? "—"}:{settings.mailPort ?? "—"}</dd>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2">
                <dt className="text-slate-500">{t.admin.mailSender}</dt>
                <dd className="font-medium text-slate-200">{settings.mailDefaultSender ?? "—"}</dd>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2">
                <dt className="text-slate-500">{t.admin.mailStatus}</dt>
                <dd>
                  <Badge variant={settings.mailPasswordConfigured ? "success" : "warning"}>
                    {settings.mailPasswordConfigured ? t.admin.configured : t.admin.notConfigured}
                  </Badge>
                </dd>
              </div>
            </dl>
            {!settings.mailPasswordConfigured && (
              <p className="mt-3 rounded-lg border border-amber-500/20 bg-amber-500/[0.05] px-3 py-2 text-[11px] leading-relaxed text-amber-200/80">
                {t.errors.emailNotConfigured} Set <code className="rounded bg-black/30 px-1">MAIL_PASSWORD</code> in backend/.env.
              </p>
            )}
          </Card>

          <Card>
            <CardHeader title={t.admin.systemTitle} icon={<ShieldCheck size={18} />} />
            <p className="text-[12.5px] leading-relaxed text-slate-400">{t.disclaimer.long}</p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              <Badge variant="info">JWT</Badge>
              <Badge variant="info">Argon2id</Badge>
              <Badge variant="info">RBAC</Badge>
              <Badge variant="neutral">SQLite</Badge>
              <Badge variant="neutral">PyTorch</Badge>
            </div>
          </Card>
        </div>
      )}

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title={t.admin.createUserTitle}
        size="md"
        footer={
          <>
            <Button variant="ghost" onClick={() => setAddOpen(false)}>{t.common.cancel}</Button>
            <Button loading={createMut.isPending} onClick={createUser}>{t.admin.create}</Button>
          </>
        }
      >
        <div className="space-y-3">
          <Input label={t.admin.name} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Dr. Meera Rao" />
          <Input label={t.admin.email} type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="meera@clinic.org" />
          <Select label={t.admin.role} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            <option value="staff">{t.roles.staff}</option>
            <option value="doctor">{t.roles.doctor}</option>
            <option value="admin">{t.roles.admin}</option>
          </Select>
          <Input
            label={t.admin.password}
            type="password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            helper={t.admin.passwordHint}
          />
          {formError && <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">{formError}</div>}
        </div>
      </Modal>

      <Modal
        open={!!deactivateTarget}
        onClose={() => setDeactivateTarget(null)}
        title={t.admin.deactivate}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeactivateTarget(null)}>{t.common.cancel}</Button>
            <Button variant="danger" loading={deactivateMut.isPending} onClick={confirmDeactivate}>{t.admin.deactivate}</Button>
          </>
        }
      >
        <p className="text-sm text-slate-300">{t.admin.deactivateConfirm}</p>
        {deactivateTarget && <p className="mt-3 rounded-lg bg-white/[0.04] px-3 py-2 text-sm font-medium text-white">{deactivateTarget.name} · {deactivateTarget.email}</p>}
      </Modal>
    </div>
  );
}
