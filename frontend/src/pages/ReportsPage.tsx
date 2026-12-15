import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileText, Mail, Plus, Send } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n, useClassLabels } from "@/i18n/I18nProvider";
import { reportsApi, apiErrorMessage, downloadFile } from "@/api/client";
import { PdfPreviewModal } from "@/components/ui/PdfPreviewModal";
import { useGenerateReport, useReports, useScreenings, useEmailReport } from "@/hooks/useApi";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { PageLoader } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { useToast } from "@/components/ui/Toast";
import { formatBytes, formatDate, isValidEmail } from "@/utils/format";

export default function ReportsPage() {
  const { t } = useI18n();
  const labels = useClassLabels();
  const { user } = useAuth();
  const toast = useToast();

  const { data, isLoading, isError } = useReports();
  const { data: screeningsData } = useScreenings();
  const generateMut = useGenerateReport();
  const emailMut = useEmailReport();

  const [screeningId, setScreeningId] = useState("");
  const [emailTarget, setEmailTarget] = useState<any | null>(null);
  const [recipient, setRecipient] = useState("");
  const [emailError, setEmailError] = useState<string | null>(null);
  const [pdfTarget, setPdfTarget] = useState<any | null>(null);

  const reports = data?.items ?? [];
  const screenings = (screeningsData?.items ?? []).filter((s: any) => s.status === "predicted" || s.prediction);

  const { data: logsData } = useQuery({
    queryKey: ["emailLogs"],
    queryFn: () => reportsApi.emailLogs().then((r) => r.data.data),
    enabled: user?.role === "admin",
  });
  const logs = logsData?.items ?? [];

  const generate = async () => {
    if (!screeningId) return;
    try {
      await generateMut.mutateAsync(Number(screeningId));
      toast.success(t.toasts.reportGenerated);
      setScreeningId("");
    } catch (err) {
      toast.error(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  const openEmail = (report: any) => {
    setEmailTarget(report);
    setRecipient("");
    setEmailError(null);
  };

  const send = async () => {
    setEmailError(null);
    if (!isValidEmail(recipient)) {
      setEmailError(t.errors.invalidEmail);
      return;
    }
    try {
      await emailMut.mutateAsync({ id: emailTarget.id, recipient });
      toast.success(t.toasts.emailSent);
      setEmailTarget(null);
    } catch (err) {
      setEmailError(apiErrorMessage(err, t.errors.emailNotConfigured));
    }
  };

  return (
    <div>
      <PageHeader title={t.reports.title} subtitle={t.reports.subtitle} icon={<FileText size={22} />} />

      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card>
          <CardHeader title={t.reports.generateTitle} subtitle={t.reports.generateDesc} icon={<Plus size={18} />} />
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1">
              <Select
                label={t.reports.selectScreening}
                value={screeningId}
                onChange={(e) => setScreeningId(e.target.value)}
              >
                <option value="">{t.reports.selectScreening}</option>
                {screenings.map((s: any) => (
                  <option key={s.id} value={s.id}>
                    {s.screeningId} · {s.patientName ?? s.patientCode} · {s.prediction ? labels[s.prediction.predictedClass] : ""}
                  </option>
                ))}
              </Select>
            </div>
            <Button icon={<FileText size={16} />} disabled={!screeningId} loading={generateMut.isPending} onClick={generate}>
              {generateMut.isPending ? t.reports.generating : t.reports.generateBtn}
            </Button>
          </div>
        </Card>

        <Card>
          <CardHeader title={t.reports.emailLogs} icon={<Send size={18} />} />
          {logs.length === 0 ? (
            <p className="text-xs text-slate-500">{t.reports.noLogs}</p>
          ) : (
            <div className="space-y-2">
              {logs.slice(0, 4).map((l: any) => (
                <div key={l.id} className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                  <div className="min-w-0">
                    <p className="truncate text-xs text-slate-300">{l.recipient}</p>
                    <p className="truncate text-[10px] text-slate-600">{l.errorMessage ?? l.subject ?? l.reportId}</p>
                  </div>
                  <Badge variant={l.status === "sent" ? "success" : "danger"}>{l.status === "sent" ? t.reports.sent : t.reports.failed}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card className="mt-4" pad="p-0">
        <div className="px-5 pt-5">
          <h3 className="text-base font-semibold text-white">{t.reports.listTitle}</h3>
          <p className="mt-0.5 text-xs text-slate-500">{reports.length} {t.common.total.toLowerCase()}</p>
        </div>

        {isLoading ? (
          <div className="p-6"><PageLoader /></div>
        ) : isError ? (
          <div className="m-5 rounded-xl border border-rose-500/25 bg-rose-500/10 p-4 text-sm text-rose-200">{t.errors.loadFailed}</div>
        ) : reports.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={FileText} title={t.reports.empty} description={t.reports.emptyDesc} />
          </div>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="drv-table">
              <thead>
                <tr>
                  <th>{t.reports.reportId}</th>
                  <th>{t.reports.patient}</th>
                  <th>{t.reports.screening}</th>
                  <th>{t.reports.generated}</th>
                  <th>{t.reports.size}</th>
                  <th className="text-right">{t.common.actions}</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r: any) => (
                  <tr key={r.id}>
                    <td className="font-mono text-xs text-slate-200">{r.reportId}</td>
                    <td>
                      <p className="text-sm text-white">{r.patientName ?? "—"}</p>
                      <p className="text-[11px] text-slate-500">{r.patientCode ?? ""}</p>
                    </td>
                    <td className="font-mono text-[11px] text-slate-400">{r.screeningCode ?? `#${r.screeningId}`}</td>
                    <td className="whitespace-nowrap text-xs text-slate-400">{formatDate(r.generatedAt)}</td>
                    <td className="text-xs text-slate-500">{formatBytes(r.fileSize)}</td>
                    <td>
                      <div className="flex items-center justify-end gap-1.5">
                        <Button size="sm" variant="ghost" icon={<FileText size={14} />} onClick={() => setPdfTarget(r)}>
                          {t.reports.preview}
                        </Button>
                        <Button size="sm" variant="ghost" icon={<Download size={14} />} onClick={() => downloadFile(`/api/reports/${r.id}/download`, `${r.reportId}.pdf`)}>
                          {t.common.download}
                        </Button>
                        <Button size="sm" variant="secondary" icon={<Mail size={14} />} onClick={() => openEmail(r)}>
                          {t.common.email}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <PdfPreviewModal
        open={!!pdfTarget}
        onClose={() => setPdfTarget(null)}
        path={pdfTarget ? `/api/reports/${pdfTarget.id}/preview` : null}
        title={t.reports.preview}
        closeLabel={t.common.close}
        downloadLabel={t.common.download}
        downloadName={pdfTarget ? `${pdfTarget.reportId}.pdf` : "report.pdf"}
        openLabel={t.common.openInNewTab}
      />

      <Modal
        open={!!emailTarget}
        onClose={() => setEmailTarget(null)}
        title={t.reports.emailTitle}
        subtitle={t.reports.emailDesc}
        footer={
          <>
            <Button variant="ghost" onClick={() => setEmailTarget(null)}>{t.common.cancel}</Button>
            <Button icon={<Mail size={15} />} loading={emailMut.isPending} onClick={send}>{t.reports.sendEmail}</Button>
          </>
        }
      >
        <div className="space-y-3">
          {emailTarget && (
            <p className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2 text-xs text-slate-400">
              {emailTarget.reportId} · {emailTarget.patientName} · {t.reports.attached}
            </p>
          )}
          <Input
            label={t.reports.recipient}
            type="email"
            value={recipient}
            onChange={(e) => setRecipient(e.target.value)}
            placeholder="patient@example.com"
          />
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
