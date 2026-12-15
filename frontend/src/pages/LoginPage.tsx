import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, AlertTriangle, Eye, EyeOff, Key, Lock, Mail, Shield, ShieldCheck, User } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useI18n } from "@/i18n/I18nProvider";
import { apiErrorMessage } from "@/api/client";
import { useBackendStatus } from "@/hooks/useBackendStatus";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Card, CardHeader } from "@/components/ui/Card";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { Logo } from "@/components/brand/Logo";
import { useToast } from "@/components/ui/Toast";

export default function LoginPage() {
  const { t } = useI18n();
  const { login, isAuthenticated, loading } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const toast = useToast();
  const { isHealthy: backendHealthy, checkNow: checkBackend } = useBackendStatus({
    enabled: true,
    initialCheck: true,
  });

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const nextParam = params.get("next");
  const next = nextParam && nextParam.startsWith("/") && !nextParam.startsWith("//") ? nextParam : "/dashboard";

  useEffect(() => {
    if (!loading && isAuthenticated) navigate(next, { replace: true });
  }, [isAuthenticated, loading, navigate, next]);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    // Backend readiness check before any API call
    if (backendHealthy === false) {
      setError("Backend server is not available. Please wait for it to start or click Retry.");
      return;
    }
    if (backendHealthy === null) {
      setError("Checking backend connection… please wait.");
      return;
    }

    if (!email.trim() || !password) {
      setError(t.errors.required);
      return;
    }
    setSubmitting(true);
    try {
      await login(email, password);
      toast.success(t.toasts.loginSuccess);
      navigate(next, { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err, t.login.signIn));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoFill = (emailValue: string, passwordValue: string, roleLabel: string) => {
    setEmail(emailValue);
    setPassword(passwordValue);
    toast.success(`${t.login.demoFilled} ${roleLabel}`);
  };

  return (
    <div className="relative flex min-h-screen bg-[#0b1020]">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute inset-0 drv-bg-grid opacity-50" />
        <div className="absolute -left-24 top-0 h-[420px] w-[420px] rounded-full bg-[#264b79]/25 blur-[120px]" />
        <div className="absolute bottom-0 right-0 h-[380px] w-[380px] rounded-full bg-[#8a5cf0]/10 blur-[120px]" />
      </div>

      {/* Brand panel */}
      <div className="relative z-10 hidden w-[46%] flex-col justify-between border-r border-white/[0.06] bg-[#0a0f1c]/70 p-10 lg:flex">
        <Link to="/">
          <Logo size={40} />
        </Link>
        <div className="max-w-md">
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            <span className="inline-flex items-center gap-2 rounded-full border border-[#38d5f5]/25 bg-[#38d5f5]/[0.06] px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-[#8fe7f8]">
              <ShieldCheck size={12} /> {t.common.poweredBy}
            </span>
            <h1 className="mt-5 text-3xl font-bold leading-tight tracking-tight text-white">
              {t.landing.heroTitle1}
              <br />
              <span className="drv-gradient-text">{t.landing.heroHighlight}</span>
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-slate-400">{t.landing.heroSub}</p>

            <div className="mt-8 space-y-2.5">
              {[t.landing.feature1Title, t.landing.feature2Title, t.landing.feature4Title, t.landing.feature5Title].map((f) => (
                <div key={f} className="flex items-center gap-2.5 text-sm text-slate-300">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#38d5f5] shadow-[0_0_8px_#38d5f5]" />
                  {f}
                </div>
              ))}
            </div>
          </motion.div>
        </div>
        <p className="text-[11px] leading-relaxed text-slate-600">{t.disclaimer.long}</p>
      </div>

      {/* Form panel */}
      <div className="relative z-10 flex flex-1 flex-col">
        <div className="flex items-center justify-between p-5">
          <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white">
            <ArrowLeft size={14} /> {t.login.backHome}
          </Link>
          <LanguageSwitcher />
        </div>

        <div className="flex flex-1 items-center justify-center px-4 pb-10">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45 }}
            className="w-full max-w-md"
          >
            <div className="mb-8 lg:hidden">
              <Logo size={40} />
            </div>

            <div className="drv-panel rounded-2xl p-7 sm:p-8">
              <h2 className="text-xl font-bold tracking-tight text-white">{t.login.title}</h2>
              <p className="mt-1 text-sm text-slate-400">{t.login.subtitle}</p>

              <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
                <Input
                  label={t.login.emailLabel}
                  type="email"
                  autoComplete="username"
                  placeholder={t.login.emailPlaceholder}
                  leftIcon={<Mail size={16} />}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
                <Input
                  label={t.login.passwordLabel}
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="••••••••"
                  leftIcon={<Lock size={16} />}
                  rightIcon={
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      className="text-slate-500 transition hover:text-slate-200"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />

                {error && (
                  <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200" role="alert">
                    {error}
                  </div>
                )}

                {backendHealthy === false && (
                  <div className="mb-3 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3">
                    <AlertTriangle size={16} className="text-amber-600 shrink-0" />
                    <span className="text-xs text-amber-700">
                      Backend not ready.{" "}
                      <button
                        type="button"
                        onClick={checkBackend}
                        className="text-sm font-medium text-amber-900 hover:underline ml-1"
                      >
                        Retry connection
                      </button>
                    </span>
                  </div>
                )}

                <Button
                  type="submit"
                  fullWidth
                  size="lg"
                  loading={submitting}
                  disabled={submitting || backendHealthy === false || backendHealthy === null}
                >
                  {backendHealthy === false
                    ? "Backend not available"
                    : backendHealthy === null
                    ? "Checking backend…"
                    : submitting
                    ? t.login.signingIn
                    : t.login.signIn}
                </Button>
              </form>

              <div className="mt-5 flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                <p className="text-[11px] leading-relaxed text-slate-500">{t.login.securityNote}</p>
              </div>

              {/* Demo login shortcut buttons */}
              <div className="mt-5 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
                <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-3">
                  {t.login.demoQuickLogin}
                </h3>
                <div className="grid sm:grid-cols-2 gap-3">
                  <Button
                    onClick={() =>
                      handleDemoFill("admin@drvisionai.local", "ChangeMe-2026", t.login.roleAdmin)
                    }
                    variant="outline"
                    disabled={backendHealthy === false || backendHealthy === null}
                    className="flex items-center justify-between gap-2 text-left hover:bg-white/5 transition-all group"
                  >
                    <div className="flex items-center gap-2">
                      <Shield size={18} className="text-blue-400 group-hover:text-blue-300 transition-colors" />
                      <span className="font-medium text-sm">{t.login.btnAdminDemo}</span>
                    </div>
                    <span className="text-xs text-slate-500 font-mono">admin@drvisionai.local</span>
                  </Button>
                  <Button
                    onClick={() =>
                      handleDemoFill("operator@drvisionai.local", "ChangeMe-2026", t.login.roleStaff)
                    }
                    variant="outline"
                    disabled={backendHealthy === false || backendHealthy === null}
                    className="flex items-center justify-between gap-2 text-left hover:bg-white/5 transition-all group"
                  >
                    <div className="flex items-center gap-2">
                      <User size={18} className="text-purple-400 group-hover:text-purple-300 transition-colors" />
                      <span className="font-medium text-sm">{t.login.btnStaffDemo}</span>
                    </div>
                    <span className="text-xs text-slate-500 font-mono">operator@drvisionai.local</span>
                  </Button>
                </div>
                <p className="mt-3 text-[11px] text-slate-500">
                  ⚠ {t.login.demoWarning}
                </p>
              </div>
            </div>

            <p className="mt-5 text-center text-[11px] text-slate-500">{t.login.demoNote}</p>
            <p className="mt-1 text-center text-[11px] text-slate-600">{t.login.noAccess}</p>
            <p className="mt-1 text-center text-[11px] text-slate-600">
              Don't have an account?{" "}
              <Link to="/signup" className="font-semibold text-[#38d5f5] hover:text-[#8fe7f8] underline underline-offset-4">
                Create one
              </Link>
            </p>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
