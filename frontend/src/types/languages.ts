export type Language =
  | "en" | "hi" | "bn" | "te" | "mr" | "ta" | "gu" | "kn" | "ml"
  | "or" | "pa" | "as" | "ur" | "sa" | "kok" | "mni" | "sd"
  | "doi" | "ks" | "ne" | "sat" | "ma" | "br";

export interface LanguageDef {
  code: Language;
  nativeName: string;
  english: string;
  script: string;
  rtl: boolean;
}

export const ALL_LANGUAGES: LanguageDef[] = [
  { code: "en", nativeName: "English", english: "English", script: "Latin", rtl: false },
  { code: "hi", nativeName: "हिन्दी", english: "Hindi", script: "Devanagari", rtl: false },
  { code: "bn", nativeName: "বাংলা", english: "Bengali", script: "Bengali", rtl: false },
  { code: "te", nativeName: "తెలుగు", english: "Telugu", script: "Telugu", rtl: false },
  { code: "mr", nativeName: "मराठी", english: "Marathi", script: "Devanagari", rtl: false },
  { code: "ta", nativeName: "தமிழ்", english: "Tamil", script: "Tamil", rtl: false },
  { code: "gu", nativeName: "ગુજરાતી", english: "Gujarati", script: "Gujarati", rtl: false },
  { code: "kn", nativeName: "ಕನ್ನಡ", english: "Kannada", script: "Kannada", rtl: false },
  { code: "ml", nativeName: "മലയാളം", english: "Malayalam", script: "Malayalam", rtl: false },
  { code: "or", nativeName: "ଓଡ଼ିଆ", english: "Odia", script: "Odia", rtl: false },
  { code: "pa", nativeName: "ਪੰਜਾਬੀ", english: "Punjabi", script: "Gurmukhi", rtl: false },
  { code: "as", nativeName: "অসমীয়া", english: "Assamese", script: "Bengali", rtl: false },
  { code: "ur", nativeName: "اردو", english: "Urdu", script: "Arabic", rtl: true },
  { code: "sa", nativeName: "संस्कृतम्", english: "Sanskrit", script: "Devanagari", rtl: false },
  { code: "kok", nativeName: "कोंकणी", english: "Konkani", script: "Devanagari", rtl: false },
  { code: "mni", nativeName: "মৈতৈলোন্", english: "Manipuri (Meitei)", script: "Bengali", rtl: false },
  { code: "sd", nativeName: "سنڌي", english: "Sindhi", script: "Arabic", rtl: true },
  { code: "doi", nativeName: "डोगरी", english: "Dogri", script: "Devanagari", rtl: false },
  { code: "ks", nativeName: "कॉशुर", english: "Kashmiri", script: "Devanagari", rtl: false },
  { code: "ne", nativeName: "नेपाली", english: "Nepali", script: "Devanagari", rtl: false },
  { code: "sat", nativeName: "ᱥᱟᱱᱛᱟᱲᱤ", english: "Santali", script: "Ol Chiki", rtl: false },
  { code: "ma", nativeName: "मैथिली", english: "Maithili", script: "Devanagari", rtl: false },
  { code: "br", nativeName: "बोरो", english: "Bodo", script: "Devanagari", rtl: false },
];
