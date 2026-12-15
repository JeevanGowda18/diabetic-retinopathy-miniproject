"""Central language manager for DR Vision AI multilingual support.

Loads language packs on demand (one at a time to conserve RAM on 8GB devices).
Each language pack contains:
  - metadata.json: language code, native name, script, ASR/TTS model config
  - ui.json: UI translations
  - medical.json: medical phrase translations
  - intent.json: intent recognition examples
  - asr_config.json: ASR model settings
  - tts_config.json: TTS model settings
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Optional

LANGUAGE_PACKS_DIR = Path(__file__).resolve().parents[3] / "language_packs"

# All 22 Indian scheduled languages with their codes, native names, and scripts
SUPPORTED_LANGUAGES = {
    "en":  {"native": "English",          "script": "Latin",  "name": "English"},
    "hi":  {"native": "हिन्दी",            "script": "Devanagari", "name": "Hindi"},
    "bn":  {"native": "বাংলা",             "script": "Bengali", "name": "Bengali"},
    "te":  {"native": "తెలుగు",           "script": "Telugu", "name": "Telugu"},
    "mr":  {"native": "मराठी",            "script": "Devanagari", "name": "Marathi"},
    "ta":  {"native": "தமிழ்",            "script": "Tamil", "name": "Tamil"},
    "gu":  {"native": "ગુજરાતી",          "script": "Gujarati", "name": "Gujarati"},
    "kn":  {"native": "ಕನ್ನಡ",            "script": "Kannada", "name": "Kannada"},
    "ml":  {"native": "മലയാളം",          "script": "Malayalam", "name": "Malayalam"},
    "or":  {"native": "ଓଡ଼ିଆ",            "script": "Odia", "name": "Odia"},
    "pa":  {"native": "ਪੰਜਾਬੀ",           "script": "Gurmukhi", "name": "Punjabi"},
    "as":  {"native": "অসমীয়া",          "script": "Bengali", "name": "Assamese"},
    "ur":  {"native": "اردو",             "script": "Arabic", "name": "Urdu"},
    "sa":  {"native": "संस्कृतम्",        "script": "Devanagari", "name": "Sanskrit"},
    "kok": {"native": "कोंकणी",           "script": "Devanagari", "name": "Konkani"},
    "mni": {"native": "মৈতৈলোন্",        "script": "Bengali", "name": "Manipuri (Meitei)"},
    "sd":  {"native": "سنڌي",             "script": "Arabic", "name": "Sindhi"},
    "doi": {"native": "डोगरी",            "script": "Devanagari", "name": "Dogri"},
    "ks":  {"native": "कॉशुर / कॉशُر",    "script": "Devanagari", "name": "Kashmiri"},
    "ne":  {"native": "नेपाली",           "script": "Devanagari", "name": "Nepali"},
    "sat": {"native": "ᱥᱟᱱᱛᱟᱲᱤ",          "script": "Ol Chiki", "name": "Santali"},
    "bho": {"native": "भोजपुरी",          "script": "Devanagari", "name": "Bhojpuri"},
    "ma":  {"native": "मैथिली",           "script": "Devanagari", "name": "Maithili"},
    "br":  {"native": "बोरो",             "script": "Devanagari", "name": "Bodo"},
}


# Whisper language codes (multilingual Whisper supports these)
WHISPER_LANG_CODES = {
    "en": "en", "hi": "hi", "bn": "bn", "te": "te", "mr": "mr", "ta": "ta",
    "gu": "gu", "kn": "kn", "ml": "ml", "or": "or", "pa": "pa", "as": "as",
    "ur": "ur", "sa": "sa", "kok": "kok", "mni": "mni", "sd": "sd",
    "doi": "doi", "ks": "ks", "ne": "ne", "sat": "sat", "ma": "ma", "br": "br",
}

# Piper TTS voice codes (approximate mapping)
PIPER_VOICES = {
    "en": "en_US-lessac-medium",
    "hi": "hi_IN-...",
    "bn": "bn_BD-...",
    "te": "te_IN-...",
    "mr": "mr_IN-...",
    "ta": "ta_IN-...",
    "gu": "gu_IN-...",
    "kn": "kn_IN-...",
    "ml": "ml_IN-...",
    "or": "or_IN-...",
    "pa": "pa_IN-...",
    "as": "as_IN-...",
    "ur": "ur_PK-...",
}


class LanguageManager:
    """Manages language packs, loading one at a time to conserve RAM."""

    _instance: Optional["LanguageManager"] = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._current_pack = None
                    cls._instance._current_code = None
                    cls._instance._cache = {}
        return cls._instance

    def pack_dir(self, lang_code: str) -> Path:
        """Return the directory for a language pack."""
        return LANGUAGE_PACKS_DIR / lang_code

    def is_supported(self, lang_code: str) -> bool:
        return lang_code in SUPPORTED_LANGUAGES

    def get_language_info(self, lang_code: str) -> dict[str, Any]:
        """Get metadata for a language."""
        info = SUPPORTED_LANGUAGES.get(lang_code)
        if info is None:
            raise ValueError(f"Unsupported language: {lang_code}")
        return {"code": lang_code, **info}

    def get_all_languages(self) -> list[dict[str, str]]:
        """Return list of all supported languages with code, native name, script."""
        return [
            {"code": code, "native": info["native"], "script": info["script"], "english": info["name"]}
            for code, info in SUPPORTED_LANGUAGES.items()
        ]

    def load_pack(self, lang_code: str) -> dict[str, Any]:
        """Load a language pack from disk (cached). Only one pack is kept active."""
        if lang_code in self._cache:
            self._current_code = lang_code
            self._current_pack = self._cache[lang_code]
            return self._current_pack

        pack_dir = self.pack_dir(lang_code)
        if not pack_dir.exists():
            raise FileNotFoundError(f"Language pack not found: {pack_dir}")

        pack = {}
        for fname in ["metadata.json", "ui.json", "medical.json", "intent.json",
                      "asr_config.json", "tts_config.json"]:
            fpath = pack_dir / fname
            if fpath.exists():
                with open(fpath, "r", encoding="utf-8") as f:
                    pack[fname.replace(".json", "")] = json.load(f)
            else:
                pack[fname.replace(".json", "")] = {}

        # Release previous pack from cache if we're over limit (keep just current)
        self._cache = {lang_code: pack}
        self._current_pack = pack
        self._current_code = lang_code
        return pack

    def unload_pack(self):
        """Release the current language pack from memory."""
        self._cache = {}
        self._current_pack = None
        self._current_code = None

    def get_ui(self, lang_code: str) -> dict[str, Any]:
        """Get UI translations for a language."""
        if self._current_code != lang_code or self._current_pack is None:
            self.load_pack(lang_code)
        return self._current_pack.get("ui", {})

    def get_medical(self, lang_code: str) -> dict[str, Any]:
        """Get medical phrase translations for a language."""
        if self._current_code != lang_code or self._current_pack is None:
            self.load_pack(lang_code)
        return self._current_pack.get("medical", {})

    def get_intent(self, lang_code: str) -> dict[str, Any]:
        """Get intent recognition examples for a language."""
        if self._current_code != lang_code or self._current_pack is None:
            self.load_pack(lang_code)
        return self._current_pack.get("intent", {})

    def get_asr_config(self, lang_code: str) -> dict[str, Any]:
        """Get ASR model configuration for a language."""
        if self._current_code != lang_code or self._current_pack is None:
            self.load_pack(lang_code)
        return self._current_pack.get("asr_config", {})

    def get_tts_config(self, lang_code: str) -> dict[str, Any]:
        """Get TTS model configuration for a language."""
        if self._current_code != lang_code or self._current_pack is None:
            self.load_pack(lang_code)
        return self._current_pack.get("tts_config", {})


# Singleton instance
language_manager = LanguageManager()
