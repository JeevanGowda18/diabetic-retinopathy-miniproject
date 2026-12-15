import React, { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, AlertTriangle, Eye, EyeOff, Mail, Lock, ShieldCheck, UserPlus } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { authApi, apiErrorMessage } from "@/api/client";
import { useBackendStatus } from "@/hooks/useBackendStatus";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { Logo } from "@/components/brand/Logo";
import { useToast } from "@/components/ui/Toast";

type RoleOption = { value: string; label: string };

export default function SignupPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const { isHealthy: backendHealthy } = useBackendStatus({
    enabled: true,
    initialCheck: true,
  });

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    role: "staff",
    phone: "",
    showPassword: false,
    showConfirmPassword: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ROLES: RoleOption[] = [
    { value: "admin", label: t.login.roleAdmin },
    { value: "doctor", label: t.login.roleDoctor },
    { value: "staff", label: t.login.roleStaff },
  ];

  const handleChange = useCallback(
    (key: string, value: string) => {
      setForm((prev) => ({ ...prev, [key]: value }));
      if (key === "email" || key === "password" || key === "confirmPassword") setError(null);
    },
    [],
  );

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

    if (!form.name.trim()) {
      setError(t.login.signupError);
      return;
    }
    if (!form.email.trim()) {
      setError("Email address is required.");
      return;
    }
    if (!form.password) {
      setError("Password is required.");
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError(t.login.passwordsDontMatch);
      return;
    }

    setSubmitting(true);
    try {
      await authApi.signup({
        name: form.name.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
        confirmPassword: form.confirmPassword,
        role: form.role,
        phone: form.phone.trim() || undefined,
      });
      toast.success(t.login.signupSuccess);
      navigate("/login", { replace: true });
    } catch (err: any) {
      setError(apiErrorMessage(err, t.login.signupError));
    } finally {
      setSubmitting(false);
    }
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
          <Link to="/login" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-white">
            <ArrowLeft size={14} /> {t.login.backToLogin}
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
              <div className="flex items-center gap-2">
                <UserPlus size={20} className="text-[#38d5f5]" />
                <h2 className="text-xl font-bold tracking-tight text-white">{t.login.signupTitle}</h2>
              </div>
              <p className="mt-1 text-sm text-slate-400">{t.login.signupSubtitle}</p>

              <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
                <Input
                  label={t.login.nameLabel}
                  type="text"
                  autoComplete="name"
                  placeholder={t.login.namePlaceholder}
                  leftIcon={<UserPlus size={16} />}
                  value={form.name}
                  onChange={(e) => handleChange("name", e.target.value)}
                  required
                />
                <Input
                  label={t.login.emailLabelSignup}
                  type="email"
                  autoComplete="email"
                  placeholder={t.login.emailPlaceholderSignup}
                  leftIcon={<Mail size={16} />}
                  value={form.email}
                  onChange={(e) => handleChange("email", e.target.value)}
                  required
                />
                <Input
                  label={t.login.passwordLabelSignup}
                  type={form.showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder={t.login.passwordPlaceholderSignup}
                  leftIcon={<Lock size={16} />}
                  rightIcon={
                    <button
                      type="button"
                      onClick={() => setForm((prev) => ({ ...prev, showPassword: !prev.showPassword }))}
                      className="text-slate-500 transition hover:text-slate-200"
                      aria-label={form.showPassword ? "Hide password" : "Show password"}
                    >
                      {form.showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  }
                  value={form.password}
                  onChange={(e) => handleChange("password", e.target.value)}
                  required
                />
                <Input
                  label={t.login.confirmPasswordLabel}
                  type={form.showConfirmPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder={t.login.confirmPasswordPlaceholder}
                  leftIcon={<Lock size={16} />}
                  rightIcon={
                    <button
                      type="button"
                      onClick={() => setForm((prev) => ({ ...prev, showConfirmPassword: !prev.showConfirmPassword }))}
                      className="text-slate-500 transition hover:text-slate-200"
                      aria-label={form.showConfirmPassword ? "Hide password" : "Show password"}
                    >
                      {form.showConfirmPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  }
                  value={form.confirmPassword}
                  onChange={(e) => handleChange("confirmPassword", e.target.value)}
                  required
                />
                <Input
                  label={t.login.phoneLabel}
                  type="tel"
                  autoComplete="tel"
                  placeholder={t.login.phonePlaceholder}
                  leftIcon={<Mail size={16} />}
                  value={form.phone}
                  onChange={(e) => handleChange("phone", e.target.value)}
                />

                <div className="mb-2">
                  <label className="block text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
                    {t.login.roleLabel}
                  </label>
                  <div className="grid sm:grid-cols-3 gap-2">
                    {ROLES.map((role) => (
                      <Button
                        key={role.value}
                        type="button"
                        variant={form.role === role.value ? "secondary" : "outline"}
                        onClick={() => handleChange("role", role.value)}
                        disabled={backendHealthy === false || backendHealthy === null}
                        className="text-xs font-medium text-left py-2.5 transition-all hover:bg-white/5 group"
                      >
                        <span className="text-left">{role.label}</span>
                      </Button>
                    ))}
                  </div>
                </div>

                {error && (
                  <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200" role="alert">
                    {error}
                  </div>
                )}

                {backendHealthy === false && (
                  <div className="mb-3 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3">
                    <AlertTriangle size={16} className="text-amber-600 shrink-0" />
                    <span className="text-xs text-amber-700">
                      Backend not ready. Please wait for the server to start.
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
                    ? t.login.creatingAccount
                    : t.login.signupButton}
                </Button>
              </form>

              <div className="mt-5 flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-3">
                <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                <p className="text-[11px] leading-relaxed text-slate-500">{t.login.securityNote}</p>
              </div>

              <p className="mt-6 text-center">
                {t.login.signInLink} <Link to="/login" className="font-semibold text-[#38d5f5] hover:text-[#8fe7f8] underline underline-offset-4">
                  {t.login.signIn}
                </Link>
              </p>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
