import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Activity, ArrowRight, BookOpen, CheckCircle2, ClipboardList, ShieldAlert, Stethoscope, XCircle } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n } from "@/i18n/I18nProvider";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { formatDate } from "@/utils/format";

export default function StaffPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const navigate = useNavigate();

  const cans = [t.staff.can1, t.staff.can2, t.staff.can3, t.staff.can4];
  const cannots = [t.staff.cannot1, t.staff.cannot2, t.staff.cannot3, t.staff.cannot4];
  const steps = [t.staff.step1, t.staff.step2, t.staff.step3, t.staff.step4];

  return (
    <div>
      <PageHeader title={t.staff.title} subtitle={t.staff.subtitle} icon={<Activity size={22} />} />

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-4 flex flex-wrap items-center gap-3 rounded-2xl border border-[#4f8cdb]/20 bg-[#264b79]/15 px-4 py-3.5"
      >
        <Stethoscope size={18} className="shrink-0 text-[#7ab4f4]" />
        <p className="flex-1 text-[12.5px] leading-relaxed text-slate-300">{t.staff.banner}</p>
        {user?.lastLoginAt && (
          <Badge variant="neutral">
            {t.staff.lastLogin}: {formatDate(user.lastLoginAt)}
          </Badge>
        )}
      </motion.div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title={t.staff.canTitle} icon={<CheckCircle2 size={18} />} />
          <ul className="space-y-2.5">
            {cans.map((line) => (
              <li key={line} className="flex items-start gap-2.5 rounded-xl border border-emerald-500/15 bg-emerald-500/[0.04] px-3.5 py-2.5">
                <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                <span className="text-[12.5px] leading-relaxed text-slate-300">{line}</span>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <CardHeader title={t.staff.cannotTitle} icon={<ShieldAlert size={18} />} />
          <ul className="space-y-2.5">
            {cannots.map((line) => (
              <li key={line} className="flex items-start gap-2.5 rounded-xl border border-rose-500/15 bg-rose-500/[0.04] px-3.5 py-2.5">
                <XCircle size={15} className="mt-0.5 shrink-0 text-rose-400" />
                <span className="text-[12.5px] leading-relaxed text-slate-300">{line}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title={t.staff.workflowTitle} icon={<ClipboardList size={18} />} />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((step, i) => (
            <div key={step} className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-4">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#264b79]/40 text-xs font-bold text-[#9ec1ea]">
                {i + 1}
              </span>
              <p className="mt-2.5 text-[12.5px] leading-relaxed text-slate-300">{step}</p>
            </div>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap gap-2.5">
          <Button icon={<ArrowRight size={16} />} onClick={() => navigate("/screenings/new")}>
            {t.staff.quickStart}
          </Button>
          <Link to="/help">
            <Button variant="secondary" icon={<BookOpen size={16} />}>
              {t.staff.helpLink}
            </Button>
          </Link>
        </div>
      </Card>

      <p className="mt-4 rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3 text-[11px] leading-relaxed text-slate-500">
        {t.disclaimer.long}
      </p>
    </div>
  );
}
