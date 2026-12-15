import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useDropzone } from "react-dropzone";
import { AlertTriangle, CheckCircle2, ImagePlus, ScanEye, ShieldCheck, Trash2, Upload, UserRound } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { usePatients, useStartScreening, useUploadImage } from "@/hooks/useApi";
import { apiErrorMessage } from "@/api/client";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { PageLoader } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { EyeScanAnimation } from "@/components/screening/EyeScanAnimation";

const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/jpg", "image/png"];

export default function ScreeningPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const [params] = useSearchParams();

  const { data: patientsData, isLoading: patientsLoading } = usePatients({ perPage: 100 });
  const patients = patientsData?.items ?? [];

  const uploadMut = useUploadImage();
  const startMut = useStartScreening();

  const [patientId, setPatientId] = useState<string>(params.get("patientId") ?? "");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string>("");
  const [uploaded, setUploaded] = useState<{ imagePath: string; width: number; height: number } | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  const [starting, setStarting] = useState(false);
  const [stage, setStage] = useState(1);
  const [elapsed, setElapsed] = useState(0);
  const startedAt = useRef<number>(0);

  const selectedPatient = useMemo(
    () => patients.find((p: any) => String(p.id) === String(patientId)) ?? null,
    [patients, patientId],
  );

  useEffect(() => {
    if (!patientId && patients.length === 1) setPatientId(String(patients[0].id));
  }, [patients, patientId]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  useEffect(() => {
    if (!starting) return;
    startedAt.current = Date.now();
    const id = window.setInterval(() => {
      const ms = Date.now() - startedAt.current;
      setElapsed(ms);
      // Visual pacing only; never advances past stage 5 until the backend responds.
      setStage(ms < 1200 ? 1 : ms < 2600 ? 2 : ms < 4200 ? 3 : ms < 6200 ? 4 : 5);
    }, 200);
    return () => window.clearInterval(id);
  }, [starting]);

  const resetImage = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setUploaded(null);
    setFileName("");
    setFileError(null);
    setUploadError(null);
  };

  const uploadFile = useCallback(
    async (file: File) => {
      setFileError(null);
      setUploadError(null);
      if (!ACCEPTED.includes(file.type)) {
        setFileError(t.errors.fileType);
        return;
      }
      if (file.size > MAX_BYTES) {
        setFileError(t.errors.fileSize);
        return;
      }
      if (!patientId) {
        setFileError(t.errors.patientRequired);
        return;
      }

      if (previewUrl) URL.revokeObjectURL(previewUrl);
      const localUrl = URL.createObjectURL(file);
      setPreviewUrl(localUrl);
      setFileName(file.name);
      setUploaded(null);

      const form = new FormData();
      form.append("file", file);
      form.append("patientId", patientId);
      try {
        const res = await uploadMut.mutateAsync(form);
        const d = res.data.data;
        setUploaded({ imagePath: d.imagePath, width: d.width, height: d.height });
        toast.success(t.toasts.imageUploaded);
      } catch (err) {
        setUploadError(apiErrorMessage(err, t.common.somethingWrong));
      }
    },
    [patientId, previewUrl, t, toast, uploadMut],
  );

  const onDrop = useCallback(
    (accepted: File[], rejected: any[]) => {
      if (rejected?.length) {
        const code = rejected[0]?.errors?.[0]?.code;
        setFileError(code === "file-too-large" ? t.errors.fileSize : t.errors.fileType);
        return;
      }
      if (accepted[0]) void uploadFile(accepted[0]);
    },
    [t, uploadFile],
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"] },
    maxFiles: 1,
    maxSize: MAX_BYTES,
    multiple: false,
  });

  const canStart = !!patientId && !!uploaded && !uploadMut.isPending && !starting;

  const startScreening = async () => {
    setStartError(null);
    if (!patientId) {
      setStartError(t.errors.patientRequired);
      return;
    }
    if (!uploaded) {
      setStartError(t.errors.imageRequired);
      return;
    }
    setStarting(true);
    setStage(1);
    setElapsed(0);
    try {
      const res = await startMut.mutateAsync({
        patientId: Number(patientId),
        imagePath: uploaded.imagePath,
        width: uploaded.width,
        height: uploaded.height,
      });
      setStage(6);
      toast.success(t.toasts.screeningStarted);
      const id = res.data?.data?.id;
      window.setTimeout(() => navigate(`/screenings/${id}`), 650);
    } catch (err) {
      setStarting(false);
      setStage(1);
      setStartError(apiErrorMessage(err, t.common.somethingWrong));
    }
  };

  if (patientsLoading) return <PageLoader text={t.common.loading} />;

  return (
    <div>
      <PageHeader
        title={t.screening.title}
        subtitle={t.screening.subtitle}
        icon={<ScanEye size={22} />}
        actions={
          <Button variant="ghost" onClick={() => navigate("/screenings")}>
            {t.results.backToScreenings}
          </Button>
        }
      />

      {patients.length === 0 ? (
        <Card className="text-center" pad="p-10">
          <UserRound size={30} className="mx-auto text-[#7ab4f4]" />
          <h3 className="mt-3 text-base font-semibold text-white">{t.patients.empty}</h3>
          <p className="mx-auto mt-1 max-w-md text-sm text-slate-400">{t.screening.patientRequired}</p>
          <Button className="mt-5" onClick={() => navigate("/patients?new=1")}>
            {t.patients.register}
          </Button>
        </Card>
      ) : starting ? (
        <Card glow pad="p-6 sm:p-8">
          <EyeScanAnimation imageUrl={previewUrl} stage={stage} elapsedMs={elapsed} t={t} />
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[1.45fr_1fr]">
          <div className="space-y-4">
            <Card>
              <CardHeader title={`1. ${t.screening.step1}`} icon={<UserRound size={18} />} />
              <Select
                value={patientId}
                onChange={(e) => setPatientId(e.target.value)}
                aria-label={t.screening.selectPatient}
              >
                <option value="">{t.screening.selectPatient}</option>
                {patients.map((p: any) => (
                  <option key={p.id} value={p.id}>
                    {p.name} · {p.patientId}{p.age != null ? ` · ${p.age} ${t.patients.years}` : ""}
                  </option>
                ))}
              </Select>
              {selectedPatient && (
                <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl border border-[#4f8cdb]/20 bg-[#264b79]/15 px-3.5 py-2.5">
                  <UserRound size={15} className="text-[#7ab4f4]" />
                  <span className="text-sm font-medium text-white">{selectedPatient.name}</span>
                  <span className="text-xs text-slate-500">{selectedPatient.patientId}</span>
                  {selectedPatient.age != null && <Badge variant="neutral">{selectedPatient.age} {t.patients.years}</Badge>}
                  {selectedPatient.gender && <Badge variant="info">{selectedPatient.gender}</Badge>}
                </div>
              )}
            </Card>

            <Card>
              <CardHeader title={`2. ${t.screening.step2}`} icon={<ImagePlus size={18} />} />
              {!previewUrl ? (
                <div
                  {...getRootProps()}
                  className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-12 text-center transition ${
                    isDragActive ? "border-[#38d5f5]/70 bg-[#38d5f5]/[0.06]" : "border-white/12 bg-white/[0.015] hover:border-[#4f8cdb]/40 hover:bg-white/[0.03]"
                  }`}
                >
                  <input {...getInputProps()} />
                  <span className="rounded-2xl border border-white/10 bg-white/[0.04] p-3 text-[#7ab4f4]">
                    <Upload size={24} />
                  </span>
                  <p className="mt-3 text-sm font-medium text-slate-200">{t.screening.uploadHint}</p>
                  <p className="mt-1 text-xs text-slate-500">{t.screening.supported}</p>
                  <Button size="sm" variant="secondary" className="mt-4" icon={<ImagePlus size={14} />}>
                    {t.screening.browse}
                  </Button>
                </div>
              ) : (
                <div className="drv-image-preview overflow-hidden rounded-2xl border border-white/10 bg-[#05070f]">
                  <div className="relative flex max-h-[380px] items-center justify-center overflow-hidden bg-black/50">
                    <img src={previewUrl} alt={t.screening.preview} className="max-h-[380px] w-auto object-contain" />
                    {uploadMut.isPending && (
                      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/55 backdrop-blur-sm">
                        <span className="h-7 w-7 animate-spin rounded-full border-2 border-white/20 border-t-[#38d5f5]" />
                        <span className="text-xs text-slate-300">{t.screening.starting}</span>
                      </div>
                    )}
                    <div className="absolute left-3 top-3">
                      {uploaded ? (
                        <Badge variant="success" icon={<CheckCircle2 size={12} />}>{t.screening.uploaded}</Badge>
                      ) : uploadError ? (
                        <Badge variant="danger" icon={<AlertTriangle size={12} />}>{t.common.error}</Badge>
                      ) : null}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/10 px-3.5 py-2.5">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-slate-200">{fileName}</p>
                      {uploaded && <p className="text-[10px] text-slate-500">{uploaded.width} × {uploaded.height} px</p>}
                    </div>
                    <div className="flex gap-2">
                      <Button size="sm" variant="secondary" onClick={() => document.querySelector<HTMLInputElement>(".drv-hidden-file-input")?.click()}>
                        {t.screening.changeImage}
                      </Button>
                      <Button size="sm" variant="ghost" icon={<Trash2 size={14} />} onClick={resetImage}>
                        {t.screening.remove}
                      </Button>
                    </div>
                  </div>
                  <input
                    className="drv-hidden-file-input hidden"
                    type="file"
                    accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void uploadFile(f);
                      e.target.value = "";
                    }}
                  />
                </div>
              )}

              {(fileError || uploadError) && (
                <div className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200" role="alert">
                  {fileError ?? uploadError}
                </div>
              )}
            </Card>

            {startError && (
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200" role="alert">
                <p className="font-semibold">{t.scanning.failedTitle}</p>
                <p className="mt-0.5 text-xs">{startError}</p>
                <p className="mt-1 text-[11px] text-rose-300/80">{t.scanning.failedText}</p>
              </div>
            )}

            <Button
              fullWidth
              size="lg"
              icon={<ScanEye size={18} />}
              disabled={!canStart}
              loading={starting}
              onClick={startScreening}
            >
              {t.screening.startAI}
            </Button>
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader title={t.screening.qualityTitle} icon={<ShieldCheck size={18} />} />
              <ul className="space-y-3">
                {[t.screening.tip1, t.screening.tip2, t.screening.tip3, t.screening.tip4].map((tip, i) => (
                  <li key={i} className="flex items-start gap-2.5 text-[12.5px] leading-relaxed text-slate-400">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#264b79]/35 text-[10px] font-bold text-[#9ec1ea]">
                      {i + 1}
                    </span>
                    {tip}
                  </li>
                ))}
              </ul>
            </Card>

            <Card>
              <CardHeader title={t.screening.step3} icon={<ScanEye size={18} />} />
              <p className="text-[12.5px] leading-relaxed text-slate-400">{t.scanning.visualizationNote}</p>
              <div className="mt-3 space-y-2">
                {[t.scanning.stage2, t.scanning.stage4, t.scanning.stage5].map((s) => (
                  <div key={s} className="flex items-center gap-2 text-[11px] text-slate-500">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#38d5f5]/70" />
                    {s}
                  </div>
                ))}
              </div>
            </Card>

            <div className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
              <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-400" />
              <p className="text-[11px] leading-relaxed text-slate-500">{t.screening.secureNote}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
