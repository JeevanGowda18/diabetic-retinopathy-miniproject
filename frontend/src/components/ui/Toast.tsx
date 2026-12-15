import React, { createContext, useContext, useState, useRef } from "react";

type ToastType = "success" | "error" | "info" | "warning";
type Toast = { id: string; type: ToastType; message: string; duration?: number };

type ToastContextType = {
  toast: (t: Omit<Toast, "id">) => void;
  success: (msg: string) => void;
  error: (msg: string) => void;
  info: (msg: string) => void;
  warning: (msg: string) => void;
};

const ToastContext = createContext<ToastContextType | null>(null);

const VARIANT_CLASSES: Record<ToastType, string> = {
  success: "border-emerald-500/40 bg-emerald-500/10 text-emerald-100",
  error: "border-rose-500/40 bg-rose-500/10 text-rose-100",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-100",
  info: "border-[#4f8cdb]/40 bg-[#264b79]/30 text-slate-100",
};

const ICONS: Record<ToastType, string> = { success: "✓", error: "✕", warning: "⚠", info: "ℹ" };

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const timers = useRef<Record<string, number>>({});

  const remove = (id: string) => {
    setToasts((t) => t.filter((x) => x.id !== id));
    if (timers.current[id]) {
      window.clearTimeout(timers.current[id]);
      delete timers.current[id];
    }
  };

  const add = (t: Omit<Toast, "id">): string => {
    const id = Math.random().toString(36).slice(2);
    setToasts((cur) => [...cur, { ...t, id }]);
    const dur = t.duration ?? (t.type === "error" ? 5000 : 3500);
    timers.current[id] = window.setTimeout(() => remove(id), dur);
    return id;
  };

  const ctx: ToastContextType = {
    toast: add,
    success: (m) => add({ type: "success", message: m }),
    error: (m) => add({ type: "error", message: m }),
    info: (m) => add({ type: "info", message: m }),
    warning: (m) => add({ type: "warning", message: m }),
  };

  return (
    <ToastContext.Provider value={ctx}>
      {children}
      <div className="drv-toast-container" aria-live="polite">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`rounded-lg border px-4 py-3 text-sm shadow-lg animate-drv-in ${VARIANT_CLASSES[t.type]}`}
          >
            <div className="flex items-start gap-2">
              <span className="mt-0.5">{ICONS[t.type]}</span>
              <span>{t.message}</span>
              <button className="ml-auto text-slate-400 hover:text-white" onClick={() => remove(t.id)}>
                ×
              </button>
            </div>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextType {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}
