import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowRight,
  CalendarDays,
  ClipboardCheck,
  FileText,
  History,
  Key,
  Plus,
  ScanEye,
  Stethoscope,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n, useClassLabels } from "@/i18n/I18nProvider";
import { useDashboard } from "@/hooks/useApi";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatCard } from "@/components/ui/StatCard";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { CLASS_COLORS, formatDate, initials } from "@/utils/format";

const tooltipStyle = {
  backgroundColor: "#0f1a2e",
  border: "1px solid rgba(255,255,255,0.1)",
  borderRadius: 12,
  color: "#e2e8f0",
  fontSize: 12,
};

export default function DashboardPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const navigate = useNavigate();
  const labels = useClassLabels();
  const { data, isLoading, isError } = useDashboard();

  if (isLoading) return <PageLoader text={t.common.loading} />;
  if (isError || !data) {
    return (
      <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">
        {t.errors.loadFailed}
      </div>
    );
  }

  const totals = data.totals ?? {};
  const stageData = (data.drStageDistribution ?? []).map((d: any) => ({
    name: labels[d.stage] ?? `Class ${d.stage}`,
    value: d.count,
    color: CLASS_COLORS[d.stage] ?? "#4f8cdb",
  }));
  const monthly = data.monthlyScreenings ?? { months: [], counts: [] };
  const monthlyData = (monthly.months ?? []).map((m: string, i: number) => ({
    month: m,
    count: monthly.counts?.[i] ?? 0,
  }));
  const recent = data.recentScreenings ?? [];
  const recentPatients = data.recentPatients ?? [];

  const banner =
    user?.role === "staff" ? t.dashboard.staffBanner : user?.role === "doctor" ? t.dashboard.doctorBanner : t.dashboard.adminBanner;

  return (
    <div>
      <PageHeader
        title={t.dashboard.title}
        subtitle={t.dashboard.subtitle}
        icon={<Activity size={22} />}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<Users size={15} />} onClick={() => navigate("/patients")}>
              {t.dashboard.viewPatients ?? t.nav.patients}
            </Button>
            <Button size="sm" icon={<Plus size={15} />} onClick={() => navigate("/screenings/new")}>
              {t.dashboard.newScreening}
            </Button>
          </>
        }
      />

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-6 flex items-start gap-3 rounded-2xl border border-[#4f8cdb]/20 bg-[#264b79]/15 px-4 py-3.5"
      >
        <Stethoscope size={18} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
        <p className="text-[12.5px] leading-relaxed text-slate-300">
          <span className="font-semibold text-white">{t.dashboard.welcome}, {user?.name}. </span>
          {banner}
        </p>
      </motion.div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t.dashboard.totalPatients} value={totals.patients ?? 0} icon={Users} tone="blue" delay={0} onClick={() => navigate("/patients")} />
        <StatCard label={t.dashboard.totalScreenings} value={totals.screenings ?? 0} icon={ScanEye} tone="cyan" delay={0.05} onClick={() => navigate("/screenings")} />
        <StatCard
          label={t.dashboard.awaitingReview}
          value={totals.screeningsAwaitingReview ?? 0}
          icon={ClipboardCheck}
          tone={totals.screeningsAwaitingReview ? "amber" : "emerald"}
          delay={0.1}
          onClick={() => navigate("/screenings?reviewStatus=pending")}
        />
        <StatCard label={t.dashboard.reportsGenerated} value={totals.reports ?? 0} icon={FileText} tone="violet" delay={0.15} onClick={() => navigate("/reports")} />
      </div>

      {/* Onboarding sign-in credentials shortcut */}
      <Card className="rounded-2xl border border-rose-500/25 bg-rose-500/5">
        <CardHeader
          title={t.dashboard.signInCredentials}
          subtitle={t.dashboard.signInSubtitle}
          icon={<Key size={18} className="text-rose-400" />}
        />
        <div className="divide-y divide-white/5 p-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <p className="text-xs text-slate-400 uppercase tracking-wider">{t.dashboard.credentialAdmin}</p>
              <p className="text-sm font-medium text-white">admin@drvisionai.local</p>
            </div>
            <div className="flex items-center gap-2 text-sm font-mono text-slate-200 bg-white/[0.04] rounded-xl px-3 py-1.5">
              <span className="text-xs text-rose-400">{t.dashboard.credentialPassword}</span>
              ChangeMe-2026
            </div>
          </div>
          <div className="mt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <p className="text-xs text-slate-400 uppercase tracking-wider">{t.dashboard.credentialStaff}</p>
              <p className="text-sm font-medium text-white">operator@drvisionai.local</p>
            </div>
            <div className="flex items-center gap-2 text-sm font-mono text-slate-200 bg-white/[0.04] rounded-xl px-3 py-1.5">
              <span className="text-xs text-rose-400">{t.dashboard.credentialPassword}</span>
              ChangeMe-2026
            </div>
          </div>
        </div>
        <p className="text-[11px] text-rose-400/70 px-5 pb-4">
          ⚠ Seeded onboarding accounts only. Change these immediately after first sign-in (docs/USER_MANAGEMENT.md).
        </p>
      </Card>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title={t.dashboard.monthlyScreenings} icon={<CalendarDays size={18} />} />
          <div className="h-[260px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthlyData} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <defs>
                  <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#38d5f5" />
                    <stop offset="100%" stopColor="#4f8cdb" stopOpacity={0.35} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis dataKey="month" tick={{ fill: "#70819b", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: "#70819b", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(79,140,219,0.08)" }} />
                <Bar dataKey="count" fill="url(#barGrad)" radius={[6, 6, 0, 0]} maxBarSize={46} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title={t.dashboard.drDistribution} icon={<Activity size={18} />} />
          {stageData.length === 0 ? (
            <div className="flex h-[260px] items-center justify-center text-center text-xs text-slate-500">
              {t.dashboard.emptyDesc}
            </div>
          ) : (
            <>
              <div className="h-[190px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={stageData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={3} stroke="none">
                      {stageData.map((s: any) => (
                        <Cell key={s.name} fill={s.color} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 space-y-1.5">
                {stageData.map((s: any) => (
                  <div key={s.name} className="flex items-center justify-between text-[11px]">
                    <span className="flex items-center gap-2 text-slate-400">
                      <span className="h-2 w-2 rounded-full" style={{ background: s.color }} />
                      {s.name}
                    </span>
                    <span className="font-semibold text-slate-200">{s.value}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </Card>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" pad="p-0">
          <div className="flex items-center justify-between px-5 pt-5">
            <h3 className="text-base font-semibold text-white">{t.dashboard.recentScreenings}</h3>
            <Link to="/screenings" className="inline-flex items-center gap-1 text-xs font-semibold text-[#7ab4f4] hover:text-[#38d5f5]">
              {t.common.viewAll} <ArrowRight size={13} />
            </Link>
          </div>
          {recent.length === 0 ? (
            <div className="p-5">
              <EmptyState
                icon={ScanEye}
                title={t.dashboard.emptyTitle}
                description={t.dashboard.emptyDesc}
                action={<Button size="sm" icon={<Plus size={15} />} onClick={() => navigate("/screenings/new")}>{t.dashboard.newScreening}</Button>}
              />
            </div>
          ) : (
            <div className="mt-3 overflow-x-auto px-1 pb-1">
              <table className="drv-table">
                <thead>
                  <tr>
                    <th>{t.common.patient}</th>
                    <th>{t.common.date}</th>
                    <th>{t.nav.screenings}</th>
                    <th>{t.results.reviewStatus}</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {recent.map((s: any) => (
                    <tr key={s.id} className="cursor-pointer" onClick={() => navigate(`/screenings/${s.id}`)}>
                      <td>
                        <p className="font-medium text-white">{s.patientName ?? "—"}</p>
                        <p className="text-[11px] text-slate-500">{s.patientCode ?? `#${s.patientId}`}</p>
                      </td>
                      <td className="whitespace-nowrap text-xs text-slate-400">{formatDate(s.screeningDate)}</td>
                      <td>
                        {s.prediction ? (
                          <Badge variant={s.prediction.predictedClass === 0 ? "success" : s.prediction.predictedClass >= 3 ? "danger" : "warning"}>
                            {labels[s.prediction.predictedClass] ?? s.prediction.classLabel}
                          </Badge>
                        ) : (
                          <span className="text-xs text-slate-500">{t.common.notAvailable}</span>
                        )}
                      </td>
                      <td>
                        <Badge variant={reviewBadgeVariant(s.reviewStatus)}>
                          {s.reviewStatus === "confirmed" ? t.results.confirmed : s.reviewStatus === "rejected" ? t.results.rejected : t.results.pending}
                        </Badge>
                      </td>
                      <td className="text-right">
                        <div className="flex items-center justify-end gap-3">
                          <Link
                            to={`/patients/${s.patientId}/history`}
                            onClick={(e) => e.stopPropagation()}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#7ab4f4] hover:text-[#38d5f5]"
                          >
                            <History size={12} /> {t.history.openHistory}
                          </Link>
                          <ArrowRight size={14} className="text-slate-600" />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title={t.dashboard.quickActions} />
            <div className="space-y-2">
              <Button fullWidth variant="secondary" icon={<Plus size={16} />} onClick={() => navigate("/screenings/new")}>
                {t.dashboard.newScreening}
              </Button>
              <Button fullWidth variant="secondary" icon={<Users size={16} />} onClick={() => navigate("/patients?new=1")}>
                {t.dashboard.addPatient}
              </Button>
              <Button fullWidth variant="secondary" icon={<FileText size={16} />} onClick={() => navigate("/reports")}>
                {t.dashboard.viewReports}
              </Button>
            </div>
          </Card>

          <Card>
            <CardHeader title={t.dashboard.recentPatients} />
            {recentPatients.length === 0 ? (
              <p className="text-xs text-slate-500">{t.patients.emptyDesc}</p>
            ) : (
              <div className="space-y-2">
                {recentPatients.slice(0, 5).map((p: any) => (
                  <Link
                    key={p.id}
                    to={`/patients/${p.id}`}
                    className="flex items-center gap-2.5 rounded-xl border border-white/[0.05] bg-white/[0.02] px-3 py-2 transition hover:border-[#4f8cdb]/30 hover:bg-white/[0.04]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#264b79]/40 text-[11px] font-bold text-[#9ec1ea]">
                      {initials(p.name)}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-xs font-semibold text-slate-100">{p.name}</span>
                      <span className="block text-[10px] text-slate-500">{p.patientId} · {p.age ?? "—"} {t.patients.years}</span>
                    </span>
                    <ArrowRight size={13} className="text-slate-600" />
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
