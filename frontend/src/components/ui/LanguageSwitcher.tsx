import React from "react";
import { useI18n } from "@/i18n/I18nProvider";
import { LANGUAGES } from "@/i18n/translations";
import type { Language } from "@/types/languages";
import { Globe } from "lucide-react";

export const LanguageSwitcher: React.FC<{ compact?: boolean; className?: string }> = ({ compact = false, className = "" }) => {
  const { language, setLanguage, t } = useI18n();
  return (
    <label className={`inline-flex items-center gap-2 ${className}`}>
      <Globe size={15} className="text-slate-500" aria-hidden />
      <span className="sr-only">{t.common.language}</span>
      <select
        aria-label={t.common.language}
        value={language}
        onChange={(e) => setLanguage(e.target.value as Language)}
        className={`cursor-pointer rounded-lg border border-white/10 bg-white/[0.05] py-1.5 text-xs text-slate-200 outline-none transition hover:border-white/20 focus:border-[#4f8cdb]/70 ${
          compact ? "pl-2 pr-1" : "px-3"
        }`}
      >
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code} className="bg-[#0f1a2e]">
            {l.nativeName}
          </option>
        ))}
      </select>
    </label>
  );
};

export default LanguageSwitcher;
