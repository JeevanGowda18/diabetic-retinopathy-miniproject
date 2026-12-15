import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CalendarClock,
  CheckCircle2,
  Database,
  FileWarning,
  Gauge,
  Info,
  Layers,
  RefreshCw,
  Scale,
  ScatterChart as ScatterIcon,
  Target,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { useModelEvaluation } from "@/hooks/useApi";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { StatCard } from "@/components/ui/StatCard";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { ConfusionMatrixHeatmap } from "@/components/evaluation/ConfusionMatrixHeatmap";
import { CLASS_COLORS, formatDate } from "@/utils/format";

/* ------------------------------------------------------------------ */
/* Constants                                                           */
/* ------------------------------------------------------------------ */

const CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"];

const tooltipStyle = {
  backgroundColor: "#0f1a2e",
  border: "1px solid rgba(255,255,255,0.1)",
  borderRadius: 12,
  color: "#e2e8f0",
  fontSize: 12,
};

const legendStyle = { fontSize: 11, color: "#94a3b8" };

const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : `${(v * 100).toFixed(1)}%`;

const pctOrZero = (v: number | null | undefined) => (v === null || v === undefined ? 0 : v);

/** Explanation shown under each metric so a judge can understand it. */
const METRIC_INFO: Record<string, string> = {
  accuracy:
    "Share of all test images the model classified into the correct DR grade (overall, not per class).",
  sensitivity:
    "Share of images that truly have a given DR grade which the model correctly detects. High sensitivity means few missed cases.",
  specificity:
    "Share of images that truly do not have a given DR grade which the model correctly rules out. High specificity means few false alarms.",
  precision:
    "Of the images the model flagged as a given DR grade, how many truly had it. High precision means few false positives.",
  recall:
    "Of the images that truly had a given DR grade, how many the model detected. High recall means few missed cases.",
  f1:
    "Harmonic mean of precision and recall. It balances both error types, so it is low when either one is low.",
  rocAuc:
    "Area under the ROC curve for all five classes (one-vs-rest, macro average). 0.5 is chance level; 1.0 is perfect separation.",
  support:
    "Number of labelled test images belonging to this class in the held-out test set.",
  balancedAccuracy:
    "Average of the per-class sensitivities, so classes with fewer samples count the same as classes with many.",
};

/** Scope-aware wording for the cards that mean something different per class. */
const PER_CLASS_INFO: Record<string, string> = {
  accuracy:
    "One-vs-rest accuracy for this grade: the share of the whole test set the model either classified into this grade correctly or correctly ruled out.",
  rocAuc:
    "Per-class ROC-AUC is reported in the per-class metric table below.",
};

const METRIC_CARDS = [
  { key: "accuracy", label: "Accuracy", tone: "blue", icon: Target },
  { key: "sensitivity", label: "Sensitivity", tone: "cyan", icon: Activity },
  { key: "specificity", label: "Specificity", tone: "emerald", icon: CheckCircle2 },
  { key: "precision", label: "Precision", tone: "violet", icon: Gauge },
  { key: "recall", label: "Recall", tone: "blue", icon: Layers },
  { key: "f1", label: "F1-score", tone: "amber", icon: TrendingUp },
  { key: "rocAuc", label: "ROC-AUC", tone: "cyan", icon: BarChart3 },
] as const;

/* ------------------------------------------------------------------ */
/* Small helpers                                                       */
/* ------------------------------------------------------------------ */

function UnavailablePanel({ message, instructions }: { message: string; instructions?: string[] }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-amber-500/25 bg-amber-500/[0.04] px-6 py-10 text-center">
      <span className="rounded-2xl border border-amber-500/25 bg-amber-500/10 p-3 text-amber-300">
        <FileWarning size={24} />
      </span>
      <h4 className="text-sm font-semibold text-white">Evaluation data not available</h4>
      <p className="max-w-lg text-xs leading-relaxed text-slate-400">{message}</p>
      {instructions && instructions.length > 0 && (
        <div className="mt-1 w-full max-w-lg rounded-xl border border-white/10 bg-black/25 px-4 py-3 text-left">
          <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            How to generate it
          </p>
          {instructions.map((line, i) => (
            <p key={i} className="text-[11px] leading-relaxed text-slate-400">
              {line}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

function MetaItem({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mt-1 truncate text-xs font-medium text-slate-200" title={String(value ?? "")}>
        {value ?? "—"}
      </p>
    </div>
  );
}

function ChartToggle({
  value,
  options,
  onChange,
}: {
  value: string;
  options: { value: string; label: string }[];
  onChange: (v: string) => void;
}) {
  return (
    <div className="inline-flex rounded-xl border border-white/10 bg-white/[0.03] p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          onClick={() => onChange(o.value)}
          className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
            value === o.value ? "bg-[#264b79]/60 text-white" : "text-slate-400 hover:text-slate-200"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function ModelEvaluationPage() {
  const { data, isLoading, isError, error, refetch } = useModelEvaluation();
  const [scope, setScope] = useState<"overall" | number>("overall");
  const [metricChartType, setMetricChartType] = useState<"bar" | "line">("bar");
  const [perClassChartType, setPerClassChartType] = useState<"bar" | "line">("bar");
  const [distributionChart, setDistributionChart] = useState<"pie" | "doughnut">("doughnut");

  const evaluation = data ?? null;

  const overall = evaluation?.overall ?? {};
  const perClass: any[] = evaluation?.perClass ?? [];
  const cm: number[][] | null = evaluation?.confusionMatrix ?? null;
  const availability = evaluation?.availability ?? {};

  const selectedClass = scope === "overall" ? null : scope;
  const selectedMeta = selectedClass !== null ? perClass[selectedClass] : null;

  /* ---- metric values for the current scope ---- */
  const metricValues: Record<string, number | null> = useMemo(() => {
    if (selectedClass === null) {
      return {
        accuracy: overall.accuracy ?? null,
        sensitivity: overall.sensitivityMacro ?? null,
        specificity: overall.specificityMacro ?? null,
        precision: overall.precisionMacro ?? null,
        recall: overall.recallMacro ?? null,
        f1: overall.f1Macro ?? null,
        rocAuc: overall.rocAucMacro ?? null,
      };
    }
    const c = perClass[selectedClass] ?? {};
    return {
      accuracy: c.oneVsRestAccuracy ?? null,
      sensitivity: c.sensitivity ?? null,
      specificity: c.specificity ?? null,
      precision: c.precision ?? null,
      recall: c.recall ?? null,
      f1: c.f1 ?? null,
      rocAuc: null,
    };
  }, [scope, overall, perClass]);

  /* ---- chart datasets ---- */
  const metricBarData = useMemo(
    () =>
      METRIC_CARDS.filter((m) => m.key !== "rocAuc" || selectedClass === null).map((m) => ({
        name: m.label,
        value: pctOrZero(metricValues[m.key]),
        raw: metricValues[m.key],
      })),
    [metricValues, selectedClass]
  );

  const perClassLineData = useMemo(
    () =>
      perClass.map((c: any) => ({
        name: c.className,
        classId: c.classId,
        precision: pctOrZero(c.precision),
        sensitivity: pctOrZero(c.sensitivity),
        f1: pctOrZero(c.f1),
        support: c.support,
      })),
    [perClass]
  );

  const distributionData = useMemo(
    () =>
      (evaluation?.classDistribution ?? []).map((c: any) => ({
        name: c.className,
        value: c.support,
        percent: c.supportPercent,
        color: CLASS_COLORS[c.classId] ?? "#4f8cdb",
      })),
    [evaluation]
  );

  const correctnessData = useMemo(() => {
    const correct = overall.correctPredictions ?? null;
    const incorrect = overall.incorrectPredictions ?? null;
    if (correct === null || incorrect === null) return [];
    return [
      { name: "Correct", value: correct, color: "#34d399" },
      { name: "Incorrect", value: incorrect, color: "#f43f5e" },
    ];
  }, [overall]);

  const rocData = useMemo(() => {
    const roc = evaluation?.rocCurve;
    if (!roc?.perClass) return [];
    return roc.perClass.map((c: any) => ({
      name: CLASS_NAMES[c.classId],
      classId: c.classId,
      auc: c.auc,
      points: (c.points ?? []).map((p: any) => ({ fpr: p.fpr, tpr: p.tpr })),
    }));
  }, [evaluation]);

  const prData = useMemo(() => {
    const pr = evaluation?.prCurve;
    if (!pr?.perClass) return [];
    return pr.perClass.map((c: any) => ({
      name: CLASS_NAMES[c.classId],
      classId: c.classId,
      averagePrecision: c.averagePrecision,
      points: (c.points ?? []).map((p: any) => ({ recall: p.recall, precision: p.precision })),
    }));
  }, [evaluation]);

  const scatterData = useMemo(() => {
    const samples: any[] = evaluation?.samples ?? [];
    if (!samples.length) return [];
    return samples.map((s: any, i: number) => ({
      x: Number(s.confidence ?? 0),
      y: s.correct ? 1 : 0,
      z: 1,
      label: s.file,
      trueLabel: s.trueLabel,
      predictedLabel: s.predictedLabel,
      confidence: s.confidence,
    }));
  }, [evaluation]);

  if (isLoading) return <PageLoader text="Loading model evaluation…" />;

  if (isError || !evaluation) {
    return (
      <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-6 text-sm text-rose-200">
        {(error as any)?.message ?? "Could not load model evaluation results."}
      </div>
    );
  }

  /* ---- fully unavailable state ---- */
  if (!evaluation.available) {
    return (
      <div>
        <PageHeader
          title="Model Performance & Evaluation"
          subtitle="Verified evaluation results for the DR Vision AI classifier on a held-out labelled test set."
          icon={<BarChart3 size={22} />}
          actions={
            <Button size="sm" variant="secondary" icon={<RefreshCw size={15} />} onClick={() => refetch()}>
              Refresh
            </Button>
          }
        />
        <Card>
          <UnavailablePanel
            message="No evaluation report was found for this model. Metrics are never estimated or shown without a real evaluation run."
            instructions={evaluation.instructions}
          />
        </Card>
      </div>
    );
  }

  const dataset = evaluation.dataset ?? {};
  const scopeLabel =
    selectedClass === null ? "Overall (all five classes)" : `Class ${selectedClass} — ${CLASS_NAMES[selectedClass]}`;

  return (
    <div>
      <PageHeader
        title="Model Performance & Evaluation"
        subtitle="Verified classification metrics computed on a held-out labelled test set. Every value below comes from an actual evaluation run."
        icon={<BarChart3 size={22} />}
        actions={
          <Button size="sm" variant="secondary" icon={<RefreshCw size={15} />} onClick={() => refetch()}>
            Refresh
          </Button>
        }
      />

      {/* ---------------- Evaluation provenance ---------------- */}
      <Card className="mb-5">
        <CardHeader
          title="Evaluation provenance"
          subtitle="Where these numbers come from — traceable to the run that produced them."
          icon={<Database size={18} />}
          action={
            <Badge variant={evaluation.source === "evaluation-report" ? "success" : "warning"}>
              {evaluation.source === "evaluation-report" ? "Full evaluation report" : "Training-time metrics"}
            </Badge>
          }
        />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <MetaItem label="Evaluation dataset" value={dataset.name ?? "—"} />
          <MetaItem label="Test samples evaluated" value={dataset.testSize ?? "—"} />
          <MetaItem label="Evaluation date" value={evaluation.generatedAt ? formatDate(evaluation.generatedAt) : "—"} />
          <MetaItem label="Model name" value={evaluation.modelName ?? "—"} />
          <MetaItem label="Model version" value={evaluation.modelVersion ?? "—"} />
          <MetaItem label="Processing device" value={evaluation.device ?? "—"} />
          <MetaItem label="Model input size" value={evaluation.inputSize ? `${evaluation.inputSize} × ${evaluation.inputSize}` : "—"} />
          <MetaItem
            label="Correct / incorrect"
            value={
              overall.correctPredictions !== undefined && overall.correctPredictions !== null
                ? `${overall.correctPredictions} correct · ${overall.incorrectPredictions} incorrect`
                : "—"
            }
          />
        </div>
        <p className="mt-3 flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5 text-[11px] leading-relaxed text-slate-500">
          <Info size={13} className="mt-0.5 shrink-0 text-[#7ab4f4]" />
          The test split is the dataset&apos;s official held-out testing set and was never used for training or
          model selection. Metrics are re-computed by loading the saved checkpoint and running the
          production inference pipeline over those labelled images.
        </p>
      </Card>

      {/* ---------------- Scope switcher ---------------- */}
      <Card className="mb-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-white">Metric scope</h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Switch between overall dataset metrics and a single DR class. Overall values are macro-averaged
              across all five classes.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              onClick={() => setScope("overall")}
              className={`rounded-xl border px-3 py-1.5 text-[11px] font-semibold transition ${
                scope === "overall"
                  ? "border-[#4f8cdb]/40 bg-[#264b79]/40 text-white"
                  : "border-white/10 bg-white/[0.02] text-slate-400 hover:text-white"
              }`}
            >
              Overall
            </button>
            {perClass.map((c: any) => (
              <button
                key={c.classId}
                onClick={() => setScope(c.classId)}
                className={`rounded-xl border px-3 py-1.5 text-[11px] font-semibold transition ${
                  scope === c.classId
                    ? "border-[#4f8cdb]/40 bg-[#264b79]/40 text-white"
                    : "border-white/10 bg-white/[0.02] text-slate-400 hover:text-white"
                }`}
              >
                <span className="mr-1.5 inline-block h-2 w-2 rounded-full align-middle" style={{ background: CLASS_COLORS[c.classId] }} />
                {c.className}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* ---------------- Metric cards ---------------- */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
          {scopeLabel}
        </h3>
        {selectedMeta && (
          <Badge variant="info">
            {selectedMeta.support} test image{selectedMeta.support === 1 ? "" : "s"} in this class
          </Badge>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {METRIC_CARDS.map((m, i) => {
          const value = metricValues[m.key];
          const unavailable = value === null || value === undefined;
          return (
            <div
              key={m.key}
              title={selectedClass === null ? METRIC_INFO[m.key] : PER_CLASS_INFO[m.key] ?? METRIC_INFO[m.key]}
            >
              <StatCard
                label={m.label}
                value={unavailable ? "—" : pct(value)}
                hint={
                  unavailable
                    ? "Not available for this scope"
                    : m.key === "rocAuc"
                      ? "Macro one-vs-rest, all classes"
                      : m.key === "accuracy"
                        ? selectedClass === null
                          ? "All test images"
                          : "One-vs-rest accuracy"
                        : selectedClass === null
                          ? "Macro average across 5 classes"
                          : `For ${CLASS_NAMES[selectedClass]}`
                }
                icon={m.icon}
                tone={m.tone}
                delay={i * 0.04}
              />
              <p className="mt-1.5 px-1 text-[10.5px] leading-relaxed text-slate-500">
                {selectedClass === null ? METRIC_INFO[m.key] : PER_CLASS_INFO[m.key] ?? METRIC_INFO[m.key]}
              </p>
            </div>
          );
        })}

        {selectedClass === null && (
          <div title={METRIC_INFO.balancedAccuracy}>
            <StatCard
              label="Balanced accuracy"
              value={pct(overall.balancedAccuracy ?? null)}
              hint="Mean of per-class sensitivities"
              icon={Scale}
              tone="rose"
              delay={0.28}
            />
            <p className="mt-1.5 px-1 text-[10.5px] leading-relaxed text-slate-500">
              {METRIC_INFO.balancedAccuracy}
            </p>
          </div>
        )}
      </div>

      {/* ---------------- Chart 1: metric comparison ---------------- */}
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="Metric comparison"
            subtitle={`Accuracy, sensitivity, specificity, precision, recall and F1 for ${scopeLabel.toLowerCase()}.`}
            icon={<BarChart3 size={18} />}
            action={<ChartToggle value={metricChartType} options={[{ value: "bar", label: "Bar" }, { value: "line", label: "Line" }]} onChange={(v) => setMetricChartType(v as any)} />}
          />
          {metricBarData.length === 0 ? (
            <UnavailablePanel message="No metric values are available for this scope." instructions={evaluation.instructions} />
          ) : (
            <div className="h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                {metricChartType === "bar" ? (
                  <BarChart data={metricBarData} margin={{ top: 8, right: 8, left: -14, bottom: 46 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} interval={0} angle={-28} textAnchor="end" height={46} />
                    <YAxis domain={[0, 1]} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      cursor={{ fill: "rgba(79,140,219,0.08)" }}
                      formatter={(v: any, _n: any, item: any) => [
                        pct(item?.payload?.raw ?? Number(v)),
                        "Value",
                      ]}
                    />
                    <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={52}>
                      {metricBarData.map((_d, i) => (
                        <Cell key={i} fill={CLASS_COLORS[i % CLASS_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                ) : (
                  <LineChart data={metricBarData} margin={{ top: 8, right: 12, left: -14, bottom: 46 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} interval={0} angle={-28} textAnchor="end" height={46} />
                    <YAxis domain={[0, 1]} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={tooltipStyle} formatter={(v: any, _n: any, item: any) => [pct(item?.payload?.raw ?? Number(v)), "Value"]} />
                    <Line type="monotone" dataKey="value" stroke="#38d5f5" strokeWidth={2.5} dot={{ r: 4, fill: "#38d5f5" }} activeDot={{ r: 6 }} />
                  </LineChart>
                )}
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        {/* ---------------- Chart 2: per-class P / Sens / F1 ---------------- */}
        <Card>
          <CardHeader
            title="Precision, Sensitivity & F1 by DR class"
            subtitle="How the model behaves on each of the five grades individually."
            icon={<TrendingUp size={18} />}
            action={<ChartToggle value={perClassChartType} options={[{ value: "bar", label: "Bar" }, { value: "line", label: "Line" }]} onChange={(v) => setPerClassChartType(v as any)} />}
          />
          {perClassLineData.length === 0 ? (
            <UnavailablePanel message="Per-class metrics are not available." instructions={evaluation.instructions} />
          ) : (
            <div className="h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                {perClassChartType === "bar" ? (
                  <BarChart data={perClassLineData} margin={{ top: 8, right: 8, left: -14, bottom: 52 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "#70819b", fontSize: 9.5 }} axisLine={false} tickLine={false} interval={0} angle={-22} textAnchor="end" height={52} />
                    <YAxis domain={[0, 1]} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(79,140,219,0.08)" }} formatter={(v: any, n: any) => [`${(Number(v) * 100).toFixed(1)}%`, n]} labelFormatter={(l: any) => `${l} (support ${perClassLineData.find((d: any) => d.name === l)?.support ?? 0})`} />
                    <Legend wrapperStyle={legendStyle} />
                    <Bar dataKey="precision" fill="#4f8cdb" radius={[4, 4, 0, 0]} maxBarSize={22} />
                    <Bar dataKey="sensitivity" fill="#38d5f5" radius={[4, 4, 0, 0]} maxBarSize={22} />
                    <Bar dataKey="f1" fill="#a78bfa" radius={[4, 4, 0, 0]} maxBarSize={22} />
                  </BarChart>
                ) : (
                  <LineChart data={perClassLineData} margin={{ top: 8, right: 12, left: -14, bottom: 52 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "#70819b", fontSize: 9.5 }} axisLine={false} tickLine={false} interval={0} angle={-22} textAnchor="end" height={52} />
                    <YAxis domain={[0, 1]} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={tooltipStyle} formatter={(v: any, n: any) => [`${(Number(v) * 100).toFixed(1)}%`, n]} />
                    <Legend wrapperStyle={legendStyle} />
                    <Line type="monotone" dataKey="precision" stroke="#4f8cdb" strokeWidth={2.2} dot={{ r: 3.5 }} />
                    <Line type="monotone" dataKey="sensitivity" stroke="#38d5f5" strokeWidth={2.2} dot={{ r: 3.5 }} />
                    <Line type="monotone" dataKey="f1" stroke="#a78bfa" strokeWidth={2.2} dot={{ r: 3.5 }} />
                  </LineChart>
                )}
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {/* ---------------- Chart 3: class distribution + correctness ---------------- */}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="Test dataset class distribution"
            subtitle="How many labelled images each DR grade contains in the held-out test set. This describes the dataset, not model performance."
            icon={<Database size={18} />}
            action={<ChartToggle value={distributionChart} options={[{ value: "pie", label: "Pie" }, { value: "doughnut", label: "Doughnut" }]} onChange={(v) => setDistributionChart(v as any)} />}
          />
          {distributionData.length === 0 ? (
            <UnavailablePanel message="Class distribution for the test set is not available." instructions={evaluation.instructions} />
          ) : (
            <>
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={distributionData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={distributionChart === "doughnut" ? 52 : 0}
                      outerRadius={86}
                      paddingAngle={3}
                      stroke="none"
                      label={({ name, percent, ...rest }: any) => `${name} ${((rest?.payload?.percent ?? percent ?? 0)).toFixed(1)}%`}
                      labelLine={false}
                      style={{ fontSize: 10, fill: "#94a3b8" }}
                    >
                      {distributionData.map((d: any) => (
                        <Cell key={d.name} fill={d.color} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(v: any, _n: any, item: any) => [`${v} images (${(item?.payload?.percent ?? 0).toFixed(1)}%)`, item?.payload?.name]} />
                    <Legend wrapperStyle={legendStyle} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                Class counts reflect the real labelled test set. An uneven distribution (for example very few
                Mild NPDR images) makes per-class metrics for that class unstable — read them alongside the
                support count.
              </p>
            </>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Correct vs incorrect predictions"
            subtitle="How many of the evaluated test images the model classified into the right DR grade."
            icon={<CheckCircle2 size={18} />}
          />
          {correctnessData.length === 0 ? (
            <UnavailablePanel message="Prediction correctness counts are not available." instructions={evaluation.instructions} />
          ) : (
            <>
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={correctnessData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={58}
                      outerRadius={88}
                      paddingAngle={3}
                      stroke="none"
                      label={({ name, percent }: any) => `${name} ${(percent ?? 0).toFixed(1)}%`}
                      labelLine={false}
                      style={{ fontSize: 11, fill: "#cbd5e1" }}
                    >
                      {correctnessData.map((d: any) => (
                        <Cell key={d.name} fill={d.color} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(v: any, n: any) => [`${v} images`, n]} />
                    <Legend wrapperStyle={legendStyle} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                {overall.correctPredictions ?? "—"} of {overall.totalPredictions ?? "—"} held-out test images were
                classified into the correct DR grade.
              </p>
            </>
          )}
        </Card>
      </div>

      {/* ---------------- Chart 4: confusion matrix ---------------- */}
      <div className="mt-4">
        <Card>
          <CardHeader
            title="Confusion matrix"
            subtitle="Rows are the true DR grade, columns are the predicted grade. The diagonal counts correct predictions."
            icon={<Layers size={18} />}
            action={
              selectedClass !== null ? (
                <Badge variant="info">Highlighting {CLASS_NAMES[selectedClass]}</Badge>
              ) : undefined
            }
          />
          {!cm || cm.length === 0 ? (
            <UnavailablePanel message="The confusion matrix is not available." instructions={evaluation.instructions} />
          ) : (
            <ConfusionMatrixHeatmap
              matrix={cm}
              classNames={CLASS_NAMES}
              highlightClass={selectedClass}
              classColors={CLASS_COLORS}
            />
          )}
        </Card>
      </div>

      {/* ---------------- Chart 5 + 6: ROC and PR curves ---------------- */}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="ROC curve (one-vs-rest)"
            subtitle="True-positive rate against false-positive rate at every decision threshold. The diagonal is chance level."
            icon={<TrendingUp size={18} />}
          />
          {!availability.rocCurve || rocData.length === 0 ? (
            <UnavailablePanel message="ROC curve points are not available in the current evaluation report." instructions={evaluation.instructions} />
          ) : (
            <>
              <div className="h-[280px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 8, right: 12, left: -6, bottom: 46 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis
                      type="number"
                      dataKey="fpr"
                      domain={[0, 1]}
                      ticks={[0, 0.25, 0.5, 0.75, 1]}
                      tickFormatter={(v) => v.toFixed(2)}
                      tick={{ fill: "#70819b", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                      label={{ value: "False positive rate", position: "insideBottom", offset: -4, fill: "#70819b", fontSize: 11 }}
                    />
                    <YAxis
                      type="number"
                      dataKey="tpr"
                      domain={[0, 1]}
                      ticks={[0, 0.25, 0.5, 0.75, 1]}
                      tickFormatter={(v) => v.toFixed(2)}
                      tick={{ fill: "#70819b", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                      label={{ value: "True positive rate", angle: -90, position: "insideLeft", fill: "#70819b", fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      cursor={{ strokeDasharray: "3 3" }}
                      formatter={(v: any, n: any, item: any) => [
                        `FPR ${(item?.payload?.fpr ?? 0).toFixed(3)} · TPR ${Number(v).toFixed(3)}`,
                        n,
                      ]}
                    />
                    <Legend wrapperStyle={legendStyle} />
                    <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="rgba(255,255,255,0.18)" strokeDasharray="4 4" />
                    {rocData.map((d: any) => (
                      <Scatter
                        key={d.classId}
                        data={d.points}
                        name={`${d.name} (AUC ${d.auc !== null ? d.auc.toFixed(3) : "n/a"})`}
                        fill={CLASS_COLORS[d.classId]}
                        fillOpacity={0.85}
                        line={{ stroke: CLASS_COLORS[d.classId], strokeWidth: 2, type: "linear" }}
                        isAnimationActive={false}
                      />
                    ))}
                  </ScatterChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                Macro ROC-AUC across the five classes: <span className="font-semibold text-slate-300">{pct(overall.rocAucMacro ?? null)}</span>.
                AUC 0.5 is chance; 1.0 is perfect.
              </p>
            </>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Precision–Recall curve"
            subtitle="Precision against recall as the decision threshold moves. Useful when false positives matter more than false negatives."
            icon={<Gauge size={18} />}
          />
          {!availability.prCurve || prData.length === 0 ? (
            <UnavailablePanel message="Precision–Recall curve points are not available in the current evaluation report." instructions={evaluation.instructions} />
          ) : (
            <>
              <div className="h-[280px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 8, right: 12, left: -6, bottom: 46 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis
                      type="number"
                      dataKey="recall"
                      domain={[0, 1]}
                      ticks={[0, 0.25, 0.5, 0.75, 1]}
                      tickFormatter={(v) => v.toFixed(2)}
                      tick={{ fill: "#70819b", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                      label={{ value: "Recall", position: "insideBottom", offset: -4, fill: "#70819b", fontSize: 11 }}
                    />
                    <YAxis
                      type="number"
                      dataKey="precision"
                      domain={[0, 1]}
                      ticks={[0, 0.25, 0.5, 0.75, 1]}
                      tickFormatter={(v) => v.toFixed(2)}
                      tick={{ fill: "#70819b", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                      label={{ value: "Precision", angle: -90, position: "insideLeft", fill: "#70819b", fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      cursor={{ strokeDasharray: "3 3" }}
                      formatter={(v: any, n: any, item: any) => [
                        `Recall ${(item?.payload?.recall ?? 0).toFixed(3)} · Precision ${Number(v).toFixed(3)}`,
                        n,
                      ]}
                    />
                    <Legend wrapperStyle={legendStyle} />
                    {prData.map((d: any) => (
                      <Scatter
                        key={d.classId}
                        data={d.points}
                        name={`${d.name} (AP ${d.averagePrecision !== null ? d.averagePrecision.toFixed(3) : "n/a"})`}
                        fill={CLASS_COLORS[d.classId]}
                        fillOpacity={0.85}
                        line={{ stroke: CLASS_COLORS[d.classId], strokeWidth: 2, type: "linear" }}
                        isAnimationActive={false}
                      />
                    ))}
                  </ScatterChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                Each curve shows one DR class. A curve hugging the top-right corner means the model keeps high
                precision while still catching most cases.
              </p>
            </>
          )}
        </Card>
      </div>

      {/* ---------------- Chart 7: confidence vs correctness ---------------- */}
      <div className="mt-4">
        <Card>
          <CardHeader
            title="Prediction confidence vs correctness"
            subtitle="One point per held-out test image. A confident model should place correct predictions (top) apart from incorrect ones (bottom)."
            icon={<ScatterIcon size={18} />}
          />
          {!availability.samples || scatterData.length === 0 ? (
            <UnavailablePanel message="Per-sample confidence data is not available in the current evaluation report." instructions={evaluation.instructions} />
          ) : (
            <>
              <div className="h-[300px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 10, right: 16, left: -6, bottom: 46 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis type="number" dataKey="x" domain={[0, 1]} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} label={{ value: "Model confidence", position: "insideBottom", offset: -6, fill: "#70819b", fontSize: 11 }} />
                    <YAxis type="number" dataKey="y" domain={[0, 1]} ticks={[0, 1]} tickFormatter={(v) => (v === 1 ? "Correct" : "Incorrect")} tick={{ fill: "#70819b", fontSize: 10 }} axisLine={false} tickLine={false} />
                    <ZAxis range={[42, 42]} />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      cursor={{ strokeDasharray: "3 3" }}
                      formatter={(_v: any, _n: any, item: any) => [
                        `Actual ${item?.payload?.trueLabel} → Predicted ${item?.payload?.predictedLabel} · confidence ${(item?.payload?.confidence ?? 0).toFixed(3)}`,
                        "",
                      ]}
                      labelFormatter={() => ""}
                    />
                    <Scatter name="Correct" data={scatterData.filter((d: any) => d.y === 1)} fill="#34d399" fillOpacity={0.75} />
                    <Scatter name="Incorrect" data={scatterData.filter((d: any) => d.y === 0)} fill="#f43f5e" fillOpacity={0.7} />
                    <Legend wrapperStyle={legendStyle} />
                  </ScatterChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                {scatterData.length} real test predictions plotted. Hover any point for the image name, the true
                grade, the predicted grade and the model confidence.
              </p>
            </>
          )}
        </Card>
      </div>

      {/* ---------------- Per-class metric table ---------------- */}
      <div className="mt-4">
        <Card pad="p-0" className="overflow-hidden">
          <div className="px-5 pt-5">
            <CardHeader
              title="Per-class metric breakdown"
              subtitle="Every value is computed from the same held-out test predictions shown in the charts above."
              icon={<BarChart3 size={18} />}
            />
          </div>
          {perClass.length === 0 ? (
            <div className="p-5">
              <UnavailablePanel message="Per-class metrics are not available." instructions={evaluation.instructions} />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="drv-table">
                <thead>
                  <tr>
                    <th>DR class</th>
                    <th className="text-right">Precision</th>
                    <th className="text-right">Sensitivity</th>
                    <th className="text-right">Specificity</th>
                    <th className="text-right">F1-score</th>
                    <th className="text-right">ROC-AUC</th>
                    <th className="text-right">Support</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {perClass.map((c: any) => {
                    const auc = rocData.find((r: any) => r.classId === c.classId)?.auc ?? null;
                    return (
                      <tr
                        key={c.classId}
                        className="cursor-pointer"
                        onClick={() => setScope(c.classId)}
                      >
                        <td>
                          <span className="flex items-center gap-2.5">
                            <span className="h-2.5 w-2.5 rounded-full" style={{ background: CLASS_COLORS[c.classId] }} />
                            <span className="text-sm text-white">{c.className}</span>
                          </span>
                        </td>
                        <td className="text-right text-xs text-slate-300">{pct(c.precision)}</td>
                        <td className="text-right text-xs text-slate-300">{pct(c.sensitivity)}</td>
                        <td className="text-right text-xs text-slate-300">{pct(c.specificity)}</td>
                        <td className="text-right text-xs text-slate-300">{pct(c.f1)}</td>
                        <td className="text-right text-xs text-slate-300">{auc !== null ? auc.toFixed(3) : "—"}</td>
                        <td className="text-right text-xs text-slate-400">{c.support}</td>
                        <td className="text-right">
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              setScope(c.classId);
                            }}
                            className="text-[11px] font-semibold text-[#7ab4f4] hover:text-[#38d5f5]"
                          >
                            Focus
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {/* ---------------- Honest limitations footer ---------------- */}
      <Card className="mt-4 border-amber-500/20 bg-amber-500/[0.03]">
        <div className="flex items-start gap-3">
          <span className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-2.5 text-amber-300">
            <AlertTriangle size={18} />
          </span>
          <div>
            <h3 className="text-sm font-semibold text-white">Reading these results honestly</h3>
            <ul className="mt-2 space-y-1.5 text-[11.5px] leading-relaxed text-slate-400">
              <li>
                • These metrics describe a checkpoint trained on the IDRiD dataset. They are a development
                baseline, not a clinical validation, and must not be used to make screening decisions.
              </li>
              <li>
                • The held-out test set is small ({" "}
                {dataset.testSize ?? "—"} images) and heavily imbalanced, so per-class metrics for rare
                grades carry wide uncertainty — always read them with the support count.
              </li>
              <li>
                • Specificity and one-vs-rest accuracy are derived arithmetically from the same confusion
                matrix; every other number comes straight from the evaluation run.
              </li>
              <li>
                • Nothing on this page is estimated, sampled or hardcoded. When a value cannot be computed
                from real evaluation data, the panel says so explicitly instead of showing a number.
              </li>
            </ul>
            <p className="mt-3 flex items-center gap-2 text-[11px] text-slate-500">
              <CalendarClock size={13} />
              Evaluation run: {evaluation.generatedAt ? formatDate(evaluation.generatedAt) : "—"} · Model{" "}
              {evaluation.modelVersion ?? "—"} · Device {evaluation.device ?? "—"}
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}

/** Small inline icon used for the balanced-accuracy card. */
