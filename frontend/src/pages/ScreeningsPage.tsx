import React, { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Plus, ScanEye, Search } from "lucide-react";
import { useI18n, useClassLabels } from "@/i18n/I18nProvider";
import { useScreenings } from "@/hooks/useApi";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Badge, reviewBadgeVariant } from "@/components/ui/Badge";
import { reviewStatusLabel } from "@/utils/reviewStatus";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { formatDate, pct } from "@/utils/format";

export default function ScreeningsPage() {
  const { t } = useI18n();
  const labels = useClassLabels();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [review, setReview] = useState(params.get("reviewStatus") ?? "");
  const [stage, setStage] = useState("");

  const { data, isLoading, isError } = useScreenings(review ? { reviewStatus: review } : {});
  const items = data?.items ?? [];

  const filtered = useMemo(() => {
    return items.filter((s: any) => {
      if (stage !== "" && String(s.prediction?.predictedClass ?? "") !== stage) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        return (
          (s.patientName ?? "").toLowerCase().includes(q) ||
          (s.patientCode ?? "").toLowerCase().includes(q) ||
          (s.screeningId ?? "").toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [items, stage, search]);

  const changeReview = (value: string) => {
    setReview(value);
    const next = new URLSearchParams(params);
    if (value) next.set("reviewStatus", value);
    else next.delete("reviewStatus");
    setParams(next, { replace: true });
  };

  return (
    <div>
      <PageHeader
        title={t.nav.screenings}
        subtitle={t.screening.subtitle}
        icon={<ScanEye size={22} />}
        actions={<Button icon={<Plus size={16} />} onClick={() => navigate("/screenings/new")}>{t.screening.title}</Button>}
      />

      <Card pad="p-4" className="mb-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="lg:col-span-2">
            <Input
              leftIcon={<Search size={16} />}
              placeholder={t.common.searchPlaceholder}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select value={review} onChange={(e) => changeReview(e.target.value)} aria-label={t.results.reviewStatus}>
            <option value="">{t.results.reviewStatus}: {t.common.all}</option>
            <option value="pending">{t.review.statuses.pending}</option>
            <option value="in_progress">{t.review.statuses.in_progress}</option>
            <option value="confirmed">{t.review.statuses.confirmed}</option>
            <option value="modified">{t.review.statuses.modified}</option>
            <option value="rejected">{t.review.statuses.rejected}</option>
            <option value="recapture_required">{t.review.statuses.recapture_required}</option>
          </Select>
          <Select value={stage} onChange={(e) => setStage(e.target.value)} aria-label={t.results.aiPrediction}>
            <option value="">{t.results.aiPrediction}: {t.common.all}</option>
            {labels.map((l: string, i: number) => (
              <option key={l} value={i}>{l}</option>
            ))}
          </Select>
        </div>
      </Card>

      {isLoading ? (
        <PageLoader text={t.common.loading} />
      ) : isError ? (
        <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">{t.errors.loadFailed}</div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={ScanEye}
          title={t.dashboard.emptyTitle}
          description={t.dashboard.emptyDesc}
          action={<Button icon={<Plus size={16} />} onClick={() => navigate("/screenings/new")}>{t.dashboard.newScreening}</Button>}
        />
      ) : (
        <Card pad="p-0" className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="drv-table">
              <thead>
                <tr>
                  <th>{t.common.patient}</th>
                  <th>{t.nav.screenings}</th>
                  <th>{t.common.date}</th>
                  <th>{t.results.aiPrediction}</th>
                  <th>{t.results.confidence}</th>
                  <th>{t.results.reviewStatus}</th>
                  <th className="text-right">{t.common.actions}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s: any) => (
                  <tr key={s.id}>
                    <td>
                      <Link to={`/patients/${s.patientId}`} className="font-medium text-white hover:text-[#7ab4f4]">
                        {s.patientName ?? "—"}
                      </Link>
                      <p className="text-[11px] text-slate-500">{s.patientCode ?? `#${s.patientId}`}</p>
                    </td>
                    <td className="font-mono text-[11px] text-slate-400">{s.screeningId}</td>
                    <td className="whitespace-nowrap text-xs text-slate-400">{formatDate(s.screeningDate)}</td>
                    <td>
                      {s.prediction ? (
                        <Badge variant={s.prediction.predictedClass === 0 ? "success" : s.prediction.predictedClass >= 3 ? "danger" : "warning"}>
                          {labels[s.prediction.predictedClass] ?? s.prediction.classLabel}
                        </Badge>
                      ) : (
                        <span className="text-xs text-slate-500">—</span>
                      )}
                    </td>
                    <td className="text-xs text-slate-300">{s.prediction ? pct(s.prediction.confidence) : "—"}</td>
                    <td>
                      <Badge variant={reviewBadgeVariant(s.reviewStatus)}>
                        {reviewStatusLabel(t, s.reviewStatus)}
                      </Badge>
                    </td>
                    <td className="text-right">
                      <Button size="sm" variant="ghost" onClick={() => navigate(`/screenings/${s.id}`)}>
                        {t.common.view}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-white/[0.06] px-4 py-3 text-xs text-slate-500">
            {t.common.showing} {filtered.length} {t.common.of} {items.length} {t.common.results}
          </div>
        </Card>
      )}
    </div>
  );
}
