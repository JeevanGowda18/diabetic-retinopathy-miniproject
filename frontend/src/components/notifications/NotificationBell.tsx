import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bell,
  BellRing,
  CheckCheck,
  ClipboardCheck,
  Eye,
  Flag,
  ShieldCheck,
  Stethoscope,
} from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import {
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
  useNotifications,
  type NotificationRow,
} from "@/hooks/useApi";
import { formatDate } from "@/utils/format";

/**
 * Notification bell with an unread count.
 *
 * The bell lives in the application header, so it is visible on the admin
 * dashboard and on every other page. Notifications are only ever the ones
 * addressed to the signed-in user (or their role) — the backend enforces it.
 */
export const NotificationBell: React.FC = () => {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  const { data } = useNotifications();
  const markRead = useMarkNotificationRead();
  const markAllRead = useMarkAllNotificationsRead();

  const items: NotificationRow[] = data?.items ?? [];
  const unread = data?.unreadCount ?? 0;

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const handleOpen = (notification: NotificationRow) => {
    if (!notification.isRead) {
      markRead.mutate(notification.id);
    }
    setOpen(false);
    if (notification.link) {
      navigate(notification.link);
    }
  };

  const iconFor = (type: string) => {
    switch (type) {
      case "screening_completed":
        return <ClipboardCheck size={15} />;
      case "pending_doctor_review":
        return <Eye size={15} />;
      case "doctor_approval":
        return <ShieldCheck size={15} />;
      case "flagged_for_review":
        return <Flag size={15} />;
      default:
        return <Bell size={15} />;
    }
  };

  const toneFor = (type: string) => {
    switch (type) {
      case "screening_completed":
        return "text-[#7ab4f4] bg-[#264b79]/40";
      case "pending_doctor_review":
        return "text-amber-200 bg-amber-500/15";
      case "doctor_approval":
        return "text-emerald-300 bg-emerald-500/15";
      case "flagged_for_review":
        return "text-rose-200 bg-rose-500/15";
      default:
        return "text-slate-300 bg-white/[0.06]";
    }
  };

  return (
    <div className="relative" ref={wrapRef}>
      <button
        onClick={() => setOpen((v) => !v)}
        aria-label={t.notifications.title}
        title={t.notifications.title}
        className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.04] text-slate-300 transition hover:bg-white/[0.08] hover:text-white"
      >
        {unread > 0 ? <BellRing size={17} /> : <Bell size={17} />}
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white shadow-[0_0_8px_rgba(244,63,94,0.6)]">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>

      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 4 }}
              className="absolute right-0 z-50 mt-2 w-[min(92vw,24rem)] overflow-hidden rounded-xl border border-white/10 bg-[#0f1a2e] shadow-2xl"
            >
              <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-3">
                <div className="flex items-center gap-2">
                  <Bell size={15} className="text-[#7ab4f4]" />
                  <p className="text-sm font-semibold text-white">{t.notifications.title}</p>
                  {unread > 0 && (
                    <span className="rounded-full bg-rose-500/20 px-2 py-0.5 text-[10px] font-bold text-rose-200">
                      {unread} {t.notifications.unread}
                    </span>
                  )}
                </div>
                <button
                  onClick={() => markAllRead.mutate()}
                  disabled={unread === 0 || markAllRead.isPending}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#7ab4f4] transition hover:text-[#38d5f5] disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <CheckCheck size={13} /> {t.notifications.markAllRead}
                </button>
              </div>

              <div className="max-h-[22rem] overflow-y-auto">
                {items.length === 0 ? (
                  <div className="px-4 py-8 text-center">
                    <Bell size={22} className="mx-auto text-slate-600" />
                    <p className="mt-2 text-xs text-slate-500">{t.notifications.empty}</p>
                  </div>
                ) : (
                  <ul className="divide-y divide-white/[0.05]">
                    {items.map((notification) => (
                      <li key={notification.id}>
                        <button
                          onClick={() => handleOpen(notification)}
                          className={`flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-white/[0.04] ${
                            notification.isRead ? "opacity-60" : ""
                          }`}
                        >
                          <span className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${toneFor(notification.type)}`}>
                            {iconFor(notification.type)}
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="flex items-start justify-between gap-2">
                              <span className="truncate text-xs font-semibold text-slate-100">{notification.title}</span>
                              {!notification.isRead && (
                                <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#38d5f5]" />
                              )}
                            </span>
                            {notification.description && (
                              <span className="mt-1 block line-clamp-2 text-[11px] leading-relaxed text-slate-400">
                                {notification.description}
                              </span>
                            )}
                            <span className="mt-1.5 flex flex-wrap items-center gap-2 text-[10px] text-slate-500">
                              <span>{notification.createdAt ? formatDate(notification.createdAt) : "—"}</span>
                              {notification.screeningCode && (
                                <span className="font-mono text-slate-600">{notification.screeningCode}</span>
                              )}
                              {notification.actorName && (
                                <span className="inline-flex items-center gap-1">
                                  <Stethoscope size={10} /> {notification.actorName}
                                </span>
                              )}
                            </span>
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="border-t border-white/[0.06] px-4 py-2.5">
                <p className="text-[10px] text-slate-500">{t.notifications.footer}</p>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
};

export default NotificationBell;
