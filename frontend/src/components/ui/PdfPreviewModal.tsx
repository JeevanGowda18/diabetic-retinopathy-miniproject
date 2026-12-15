import React, { useEffect, useState } from "react";
import { Download, FileWarning } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { fetchBlob } from "@/api/client";

type Props = {
  open: boolean;
  onClose: () => void;
  /** Authenticated API path, e.g. /api/reports/12/preview */
  path: string | null;
  title?: string;
  closeLabel?: string;
  downloadLabel?: string;
  downloadName?: string;
  /** Label for a "open in a browser tab" link; hidden when omitted. */
  openLabel?: string;
};

/**
 * In-app PDF preview. Patient reports are auth-protected, so the file is
 * fetched as a blob with the bearer token and rendered in an iframe. This also
 * avoids popup blockers, which can silently swallow window.open after an await.
 */
export const PdfPreviewModal: React.FC<Props> = ({
  open,
  onClose,
  path,
  title,
  closeLabel = "Close",
  downloadLabel = "Download",
  downloadName = "report.pdf",
  openLabel,
}) => {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !path) {
      setUrl(null);
      setError(null);
      return;
    }
    let active = true;
    let created: string | null = null;
    setUrl(null);
    setError(null);
    fetchBlob(path)
      .then((blob) => {
        if (!active) return;
        created = URL.createObjectURL(blob);
        setUrl(created);
      })
      .catch((err: any) => {
        if (active) setError(err?.message || "Could not load the PDF.");
      });
    return () => {
      active = false;
      if (created) URL.revokeObjectURL(created);
    };
  }, [open, path]);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      size="xl"
      footer={
        <>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl px-4 py-2 text-sm font-medium text-slate-300 transition hover:bg-white/10 hover:text-white"
          >
            {closeLabel}
          </button>
          {url && openLabel && (
            <a
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-xl px-4 py-2 text-sm font-medium text-slate-300 transition hover:bg-white/10 hover:text-white"
            >
              {openLabel}
            </a>
          )}
          {url && (
            <a
              href={url}
              download={downloadName}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#264b79] to-[#4f8cdb] px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-[#264b79]/30 transition hover:brightness-110"
            >
              <Download size={15} /> {downloadLabel}
            </a>
          )}
        </>
      }
    >
      {error ? (
        <div className="flex items-start gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200" role="alert">
          <FileWarning size={18} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      ) : url ? (
        <iframe
          title={title || "PDF preview"}
          src={url}
          className="h-[58vh] min-h-[320px] w-full rounded-xl border border-white/10 bg-white"
        />
      ) : (
        <div className="flex h-[45vh] flex-col items-center justify-center gap-3 text-sm text-slate-400">
          <span className="h-7 w-7 animate-spin rounded-full border-2 border-white/15 border-t-[#38d5f5]" />
          Loading PDF…
        </div>
      )}
    </Modal>
  );
};

export default PdfPreviewModal;
