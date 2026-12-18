import React, { useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  BookOpen,
  ChevronDown,
  ClipboardList,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  ScanEye,
  ShieldCheck,
  Stethoscope,
  Users,
  X,
} from "lucide-react";
import { useAuth, type Role } from "@/auth/AuthProvider";
import { useI18n } from "@/i18n/I18nProvider";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { ConnectionIndicator } from "@/components/ui/ConnectionIndicator";
import { NotificationBell } from "@/components/notifications/NotificationBell";
import { Logo } from "@/components/brand/Logo";
import { Badge } from "@/components/ui/Badge";

type NavItem = { to: string; label: string; icon: React.ElementType; roles?: Role[]; end?: boolean };

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [userOpen, setUserOpen] = useState(false);

  const nav: NavItem[] = [
    { to: "/dashboard", label: t.nav.dashboard, icon: LayoutDashboard, end: true },
    { to: "/patients", label: t.nav.patients, icon: Users },
    { to: "/screenings", label: t.nav.screenings, icon: ScanEye },
    { to: "/doctor-review", label: t.nav.doctorReview ?? "Doctor Review", icon: Stethoscope, roles: ["doctor", "admin"] },
    { to: "/patient-guidance", label: t.nav.patientGuidance ?? "Patient Guidance", icon: ClipboardList, roles: ["staff", "doctor", "admin"] },
    { to: "/reports", label: t.nav.reports, icon: FileText },
    { to: "/staff", label: t.nav.staff, icon: Activity, roles: ["staff"] },
    { to: "/admin", label: t.nav.admin, icon: ShieldCheck, roles: ["admin"] },
    { to: "/help", label: t.nav.help, icon: BookOpen },
    {
      to: "/model-evaluation",
      label: t.nav.modelEvaluation ?? "Model Performance & Evaluation",
      icon: BarChart3,
      roles: ["admin"],
    },
  ];

  const visible = nav.filter((n) => !n.roles || (user && n.roles.includes(user.role)));

  const roleLabel = user ? t.roles[user.role as Role] : "";

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const SidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between px-5">
        <NavLink to="/dashboard" onClick={() => setMobileOpen(false)}>
          <Logo />
        </NavLink>
        <button className="rounded-lg p-1.5 text-slate-500 hover:bg-white/10 hover:text-white lg:hidden" onClick={() => setMobileOpen(false)} aria-label="Close menu">
          <X size={18} />
        </button>
      </div>

      <div className="mx-4 mb-4 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2.5">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-600">{t.common.poweredBy}</p>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3">
        {visible.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                  isActive
                    ? "bg-gradient-to-r from-[#264b79]/70 to-[#264b79]/10 text-white shadow-[inset_0_0_0_1px_rgba(79,140,219,0.25)]"
                    : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-100"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon size={18} className={isActive ? "text-[#38d5f5]" : "text-slate-500 group-hover:text-slate-300"} />
                  <span>{item.label}</span>
                  {isActive && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-[#38d5f5] shadow-[0_0_8px_#38d5f5]" />}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-white/[0.06] p-3">
        <button
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-400 transition hover:bg-rose-500/10 hover:text-rose-200"
        >
          <LogOut size={18} />
          {t.nav.logout}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#0b1020]">
      <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
        <div className="absolute -left-40 top-0 h-[420px] w-[420px] rounded-full bg-[#264b79]/20 blur-[120px]" />
        <div className="absolute right-0 top-1/3 h-[360px] w-[360px] rounded-full bg-[#8a5cf0]/10 blur-[120px]" />
      </div>

      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-white/[0.06] bg-[#0a0f1c]/90 backdrop-blur-xl lg:block">
        {SidebarContent}
      </aside>

      {/* Mobile drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            className="fixed inset-0 z-50 lg:hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: "tween", duration: 0.25 }}
              className="absolute inset-y-0 left-0 w-72 border-r border-white/10 bg-[#0a0f1c]"
            >
              {SidebarContent}
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="relative z-10 lg:pl-64">
        <header className="sticky top-0 z-30 border-b border-white/[0.06] bg-[#0b1020]/80 backdrop-blur-xl">
          <div className="flex h-16 items-center justify-between gap-3 px-4 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                className="rounded-lg border border-white/10 p-2 text-slate-300 hover:bg-white/10 lg:hidden"
                onClick={() => setMobileOpen(true)}
                aria-label="Open menu"
              >
                <Menu size={18} />
              </button>
              <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
                <Stethoscope size={14} />
                <span>DR Vision AI</span>
                <span className="text-slate-700">/</span>
                <span className="text-slate-300">{location.pathname.split("/").filter(Boolean)[0] ?? "dashboard"}</span>
              </div>
            </div>

            <div className="flex items-center gap-2 sm:gap-3">
              <ConnectionIndicator />
              <LanguageSwitcher />
              {user && <NotificationBell />}
              {user && (
                <div className="relative">
                  <button
                    onClick={() => setUserOpen((v) => !v)}
                    className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-2.5 py-1.5 text-left transition hover:bg-white/[0.08]"
                  >
                    <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[#264b79] to-[#4f8cdb] text-xs font-bold text-white">
                      {user.name?.slice(0, 1).toUpperCase() || "U"}
                    </span>
                    <span className="hidden sm:block">
                      <span className="block max-w-[140px] truncate text-xs font-semibold text-slate-100">{user.name}</span>
                      <span className="block text-[10px] text-slate-500">{roleLabel}</span>
                    </span>
                    <ChevronDown size={14} className="text-slate-500" />
                  </button>
                  <AnimatePresence>
                    {userOpen && (
                      <>
                        <div className="fixed inset-0 z-10" onClick={() => setUserOpen(false)} />
                        <motion.div
                          initial={{ opacity: 0, y: 6 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: 4 }}
                          className="absolute right-0 z-20 mt-2 w-60 overflow-hidden rounded-xl border border-white/10 bg-[#0f1a2e] shadow-2xl"
                        >
                          <div className="border-b border-white/[0.06] px-4 py-3">
                            <p className="truncate text-sm font-semibold text-white">{user.name}</p>
                            <p className="truncate text-xs text-slate-500">{user.email}</p>
                            <div className="mt-2">
                              <Badge variant={user.role === "admin" ? "violet" : user.role === "doctor" ? "info" : "success"}>
                                {roleLabel}
                              </Badge>
                            </div>
                          </div>
                          <button
                            onClick={handleLogout}
                            className="flex w-full items-center gap-2 px-4 py-3 text-left text-sm text-slate-300 hover:bg-rose-500/10 hover:text-rose-200"
                          >
                            <LogOut size={15} /> {t.nav.logout}
                          </button>
                        </motion.div>
                      </>
                    )}
                  </AnimatePresence>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1400px] px-4 py-6 sm:px-6 lg:py-8">{children}</main>

        <footer className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-2 px-4 pb-6 text-[11px] text-slate-600 sm:px-6">
          <span>DR Vision AI · {new Date().getFullYear()}</span>
          <span>{t.disclaimer.short}</span>
        </footer>
      </div>
    </div>
  );
};

export default AppShell;
