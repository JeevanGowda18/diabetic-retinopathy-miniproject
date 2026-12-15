import React, { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { T } from "@/i18n/translations";
import { Language, ALL_LANGUAGES } from "@/types/languages";

// Dynamically import all locale JSON files
const localeMap: Record<string, any> = import.meta.glob<Record<string, any>>(
  "./locales/*.json",
  { eager: true }
);

const STORAGE_KEY = "drv_language";

type I18nContextValue = {
  lang: Language;
  language: Language;
  setLanguage: (l: Language) => void;
  toggleLanguage: () => void;
  /** Fully resolved translation tree for the active language. */
  t: any;
  /** Alias of `t` kept for compatibility with earlier components. */
  s: any;
  /** All supported languages with native names and scripts. */
  allLanguages: typeof ALL_LANGUAGES;
  /** Whether translations for the current language are loaded. */
  translationsLoaded: boolean;
  /** Whether translations are currently being loaded. */
  translationsLoading: boolean;
  /** Error message if translation loading failed. */
  translationsError: string | null;
  /** Manually load translations for a language (called on language switch). */
  loadTranslations: (l: Language) => Promise<void>;
};

const I18nContext = createContext<I18nContextValue | null>(null);

/**
 * Recursively resolve a translation node for the given language.
 * Preference order:
 *   1. The exact language key (e.g. "bn" for Bengali)
 *   2. English fallback ("en")
 *   3. The raw value if it's a string
 */
function resolve(node: any, lang: Language): any {
  if (node && typeof node === "object" && lang in node) {
    return node[lang as keyof typeof node];
  }
  if (node && typeof node === "object" && "en" in node) {
    // Fall back to English for languages without native translations
    return node.en;
  }
  if (Array.isArray(node)) return node.map((n) => resolve(n, lang));
  if (node && typeof node === "object") {
    const out: Record<string, unknown> = {};
    for (const key of Object.keys(node)) out[key] = resolve(node[key], lang);
    return out;
  }
  return node;
}

/**
 * Deep-merge loaded translations over the static T object.
 * Loaded keys take precedence; missing keys fall back to static T.
 */
function mergeWithStatic(staticTree: any, loadedTree: any, lang: Language): any {
  if (!loadedTree || typeof loadedTree !== "object") return resolve(staticTree, lang);
  if (Array.isArray(loadedTree)) return loadedTree.map((n, i) => mergeWithStatic(staticTree[i], n, lang));
  if (typeof loadedTree === "string") return loadedTree;

  const result: Record<string, unknown> = {};
  const staticKeys = staticTree && typeof staticTree === "object" ? Object.keys(staticTree) : [];
  const loadedKeys = Object.keys(loadedTree);
  const allKeys = new Set([...staticKeys, ...loadedKeys]);

  for (const key of allKeys) {
    const sVal = staticTree?.[key];
    const lVal = loadedTree?.[key];
    if (lVal !== undefined && lVal !== null) {
      result[key] = mergeWithStatic(sVal, lVal, lang);
    } else {
      result[key] = resolve(sVal, lang);
    }
  }
  return result;
}

function readInitialLanguage(): Language {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    const validLangs = ALL_LANGUAGES.map((l) => l.code);
    if (saved && validLangs.includes(saved as Language)) return saved as Language;
  } catch {
    /* ignore */
  }
  return "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(readInitialLanguage);
  const [translationsLoaded, setTranslationsLoaded] = useState(false);
  const [translationsLoading, setTranslationsLoading] = useState(false);
  const [translationsError, setTranslationsError] = useState<string | null>(null);
  const [loadedTranslations, setLoadedTranslations] = useState<Record<string, any>>({});

  const setLanguage = useCallback((l: Language) => {
    setLanguageState(l);
    try {
      localStorage.setItem(STORAGE_KEY, l);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    const langInfo = ALL_LANGUAGES.find((l) => l.code === language);
    document.documentElement.lang = language;
    document.documentElement.dir = langInfo?.rtl ? "rtl" : "ltr";
  }, [language]);

  /**
   * Load UI translations for a language from local JSON files.
   * Falls back to static T object if the file is unavailable.
   */
  const loadTranslations = useCallback(async (l: Language) => {
    setTranslationsLoading(true);
    setTranslationsError(null);
    try {
      const localeFile = localeMap[`./locales/${l}.json`];
      if (localeFile) {
        const data = localeFile.default || localeFile;
        const translations = data.translations || data;
        setLoadedTranslations(translations);
        setTranslationsLoaded(true);
      } else {
        setLoadedTranslations({});
        setTranslationsLoaded(true);
      }
    } catch (err: any) {
      // API may not be available yet - fall back to static translations
      setLoadedTranslations({});
      setTranslationsLoaded(true);
      setTranslationsError(err?.message || "Translation file unavailable - using English fallback");
    } finally {
      setTranslationsLoading(false);
    }
  }, []);

  // Load translations whenever the language changes
  useEffect(() => {
    let cancelled = false;
    (async () => {
      await loadTranslations(language);
      if (!cancelled) {
        // English, Hindi, and Kannada have static translations - mark as loaded immediately
        if (["en", "hi", "kn"].includes(language)) {
          setTranslationsLoaded(true);
        }
      }
    })();
    return () => { cancelled = true; };
  }, [language, loadTranslations]);

  const hasNativeTranslations = useCallback((l: Language) => {
    const localeData = localeMap[`./locales/${l}.json`];
    if (localeData) {
      const data = localeData.default || localeData;
      return data.translationsComplete ?? false;
    }
    return false;
  }, []);

  const value = useMemo<I18nContextValue>(() => {
    const staticResolved = resolve(T, language);
    // Merge loaded translations over static for the current language
    const merged = translationsLoaded && loadedTranslations
      ? mergeWithStatic(staticResolved, loadedTranslations, language)
      : staticResolved;
    return {
      lang: language,
      language,
      setLanguage,
      toggleLanguage: () => {
        const idx = ALL_LANGUAGES.findIndex((l) => l.code === language);
        const next = (idx + 1) % ALL_LANGUAGES.length;
        setLanguage(ALL_LANGUAGES[next].code);
      },
      t: merged,
      s: merged,
      allLanguages: ALL_LANGUAGES,
      translationsLoaded,
      translationsLoading,
      translationsError,
      loadTranslations,
      hasNativeTranslations,
    };
  }, [language, translationsLoaded, loadedTranslations, loadTranslations, translationsError]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside <I18nProvider>");
  return ctx;
}

/** Class labels in the active language, indexed 0–4. */
export function useClassLabels() {
  const { t } = useI18n();
  return [t.classes.names.c0, t.classes.names.c1, t.classes.names.c2, t.classes.names.c3, t.classes.names.c4];
}

export function useClassDescriptions() {
  const { t } = useI18n();
  return [t.classes.desc.c0, t.classes.desc.c1, t.classes.desc.c2, t.classes.desc.c3, t.classes.desc.c4];
}
