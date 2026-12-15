"""Language and voice assistant API endpoints for DR Vision AI.

Provides:
  - GET /api/languages - list all supported languages
  - GET /api/languages/{code} - get language metadata
  - GET /api/languages/{code}/ui - get UI translations
  - GET /api/languages/{code}/medical - get medical phrases
  - GET /api/languages/{code}/intent - get intent examples
  - POST /api/voice/asr - speech-to-text (offline)
  - POST /api/voice/tts - text-to-speech (offline)
  - POST /api/voice/intent - intent recognition
  - POST /api/voice/process - full pipeline: ASR -> intent -> response -> TTS
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Optional

from flask import Blueprint, jsonify, request

from app.ai.language_manager import language_manager, SUPPORTED_LANGUAGES
from app.api.errors import auth_required, error_response, json_response, require_json

logger = logging.getLogger(__name__)

bp = Blueprint("languages", __name__)

# Voice processing components (loaded lazily)
_asr_model = None
_asr_lock = threading.Lock()
_tts_engine = None
_tts_lock = threading.Lock()
_intent_classifier = None
_intent_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Language listing endpoints
# ---------------------------------------------------------------------------

@bp.route("/languages", methods=["GET"])
def list_languages():
    """Return all supported languages with metadata."""
    langs = []
    for code, info in SUPPORTED_LANGUAGES.items():
        langs.append({
            "code": code,
            "native": info["native"],
            "script": info["script"],
            "english": info["name"],
            "rtl": code in ("ur", "sd"),
        })
    return json_response(200, {"code": "OK", "data": {"languages": langs}})


@bp.route("/languages/<code>", methods=["GET"])
def get_language(code: str):
    """Get metadata for a specific language."""
    if not language_manager.is_supported(code):
        return error_response(404, f"Language not supported: {code}", "NOT_FOUND")
    info = language_manager.get_language_info(code)
    return json_response(200, {"code": "OK", "data": info})


@bp.route("/languages/<code>/ui", methods=["GET"])
def get_ui_translations(code: str):
    """Get UI translations for a language."""
    if not language_manager.is_supported(code):
        return error_response(404, f"Language not supported: {code}", "NOT_FOUND")
    try:
        ui = language_manager.get_ui(code)
        return json_response(200, {"code": "OK", "data": {"language": code, "translations": ui}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to load UI translations for %s", code)
        return error_response(500, "Failed to load translations", "SERVER_ERROR")


@bp.route("/languages/<code>/medical", methods=["GET"])
def get_medical_phrases(code: str):
    """Get medical phrase translations for a language."""
    if not language_manager.is_supported(code):
        return error_response(404, f"Language not supported: {code}", "NOT_FOUND")
    try:
        medical = language_manager.get_medical(code)
        return json_response(200, {"code": "OK", "data": {"language": code, "phrases": medical}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to load medical phrases for %s", code)
        return error_response(500, "Failed to load medical phrases", "SERVER_ERROR")


@bp.route("/languages/<code>/intent", methods=["GET"])
def get_intent_examples(code: str):
    """Get intent recognition examples for a language."""
    if not language_manager.is_supported(code):
        return error_response(404, f"Language not supported: {code}", "NOT_FOUND")
    try:
        intent = language_manager.get_intent(code)
        return json_response(200, {"code": "OK", "data": {"language": code, "intents": intent}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to load intent examples for %s", code)
        return error_response(500, "Failed to load intent examples", "SERVER_ERROR")


# ---------------------------------------------------------------------------
# Voice processing endpoints
# ---------------------------------------------------------------------------

@bp.route("/voice/asr", methods=["POST"])
@auth_required()
def speech_to_text():
    """Convert speech audio to text using offline ASR."""
    from app.api.errors import require_json
    data = require_json()
    audio_path = data.get("audioPath")
    lang_code = data.get("languageCode", "en")

    if not audio_path:
        return error_response(400, "audioPath is required", "VALIDATION_ERROR")

    try:
        text = _run_asr(audio_path, lang_code)
        return json_response(200, {"code": "OK", "data": {"text": text, "language": lang_code}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("ASR failed")
        return error_response(500, f"Speech recognition failed: {exc}", "ASR_ERROR")


@bp.route("/voice/tts", methods=["POST"])
@auth_required()
def text_to_speech():
    """Convert text to speech using offline TTS."""
    data = require_json()
    text = data.get("text")
    lang_code = data.get("languageCode", "en")

    if not text:
        return error_response(400, "text is required", "VALIDATION_ERROR")

    try:
        audio_path = _run_tts(text, lang_code)
        return json_response(200, {"code": "OK", "data": {"audioPath": audio_path, "language": lang_code}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("TTS failed")
        return error_response(500, f"Text-to-speech failed: {exc}", "TTS_ERROR")


@bp.route("/voice/intent", methods=["POST"])
@auth_required()
def recognize_intent():
    """Recognize intent from text using offline intent classifier."""
    data = require_json()
    text = data.get("text")
    lang_code = data.get("languageCode", "en")

    if not text:
        return error_response(400, "text is required", "VALIDATION_ERROR")

    try:
        intent = _recognize_intent(text, lang_code)
        return json_response(200, {"code": "OK", "data": {"intent": intent, "language": lang_code}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("Intent recognition failed")
        return error_response(500, f"Intent recognition failed: {exc}", "INTENT_ERROR")


@bp.route("/voice/process", methods=["POST"])
@auth_required()
def process_voice():
    """Full voice pipeline: ASR -> intent -> response -> TTS."""
    data = require_json()
    audio_path = data.get("audioPath")
    lang_code = data.get("languageCode", "en")
    generate_tts = data.get("generateTTS", True)

    if not audio_path:
        return error_response(400, "audioPath is required", "VALIDATION_ERROR")

    try:
        # Step 1: ASR
        asr_text = _run_asr(audio_path, lang_code)

        # Step 2: Intent recognition
        intent = _recognize_intent(asr_text, lang_code)

        # Step 3: Generate response
        response_text = _generate_response(intent, asr_text, lang_code)

        # Step 4: TTS (optional)
        audio_path_out = None
        if generate_tts:
            audio_path_out = _run_tts(response_text, lang_code)

        return json_response(200, {
            "code": "OK",
            "data": {
                "asrText": asr_text,
                "intent": intent,
                "response": response_text,
                "audioPath": audio_path_out,
                "language": lang_code,
            },
        })
    except Exception as exc:  # noqa: BLE001
        logger.exception("Voice pipeline failed")
        return error_response(500, f"Voice processing failed: {exc}", "VOICE_ERROR")


# ---------------------------------------------------------------------------
# Offline ASR (Whisper via faster-whisper or fallback)
# ---------------------------------------------------------------------------

def _run_asr(audio_path: str, lang_code: str) -> str:
    """Run offline speech recognition. Returns transcribed text."""
    global _asr_model

    with _asr_lock:
        if _asr_model is None:
            _asr_model = _load_asr_model()

    if _asr_model is None:
        # Fallback: return a placeholder indicating ASR not available
        raise RuntimeError("ASR model not available. Install faster-whisper for offline speech recognition.")

    try:
        segments, info = _asr_model.transcribe(audio_path, language=lang_code, beam_size=5)
        text = " ".join(seg.text for seg in segments).strip()
        return text
    except Exception as exc:
        logger.exception("ASR transcription failed")
        raise RuntimeError(f"ASR transcription failed: {exc}")


def _load_asr_model():
    """Load the Whisper ASR model (lazy, CPU-optimized)."""
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        logger.info("Loaded faster-whisper tiny model for offline ASR")
        return model
    except ImportError:
        logger.warning("faster-whisper not installed. ASR will be unavailable.")
        return None
    except Exception as exc:
        logger.exception("Failed to load ASR model")
        return None


# ---------------------------------------------------------------------------
# Offline TTS (Piper)
# ---------------------------------------------------------------------------

def _run_tts(text: str, lang_code: str) -> str:
    """Run offline text-to-speech. Returns path to generated audio file."""
    global _tts_engine

    with _tts_lock:
        if _tts_engine is None:
            _tts_engine = _load_tts_engine()

    if _tts_engine is None:
        raise RuntimeError("TTS engine not available. Install piper-tts for offline speech generation.")

    from app.utils.security import generate_id
    from app.config import Config
    out_folder = Path(Config.GRADCAM_FOLDER) / "tts"
    out_folder.mkdir(parents=True, exist_ok=True)
    base = generate_id("T")
    out_path = out_folder / f"{base}.wav"

    try:
        _tts_engine.synthesize(text, str(out_path), lang_code)
        return str(out_path)
    except Exception as exc:
        logger.exception("TTS synthesis failed")
        raise RuntimeError(f"TTS synthesis failed: {exc}")


def _load_tts_engine():
    """Load the TTS engine (lazy)."""
    try:
        from piper import PiperVoice
        logger.info("Loaded Piper TTS engine")
        return PiperVoice  # placeholder; actual usage depends on piper-tts API
    except ImportError:
        logger.warning("piper-tts not installed. TTS will be unavailable.")
        return None
    except Exception as exc:
        logger.exception("Failed to load TTS engine")
        return None


# ---------------------------------------------------------------------------
# Offline intent recognition (keyword + similarity)
# ---------------------------------------------------------------------------

def _recognize_intent(text: str, lang_code: str) -> dict[str, Any]:
    """Recognize intent from text. Returns intent name and confidence."""
    global _intent_classifier

    with _intent_lock:
        if _intent_classifier is None:
            _intent_classifier = _load_intent_classifier()

    # Load intent examples for this language
    try:
        intent_data = language_manager.get_intent(lang_code)
    except Exception:
        intent_data = {}

    if not intent_data:
        # Fall back to English intent examples
        try:
            intent_data = language_manager.get_intent("en")
        except Exception:
            intent_data = {}

    if _intent_classifier is not None:
        try:
            # Use embedding-based similarity
            best_intent, best_score = _classify_with_embeddings(text, intent_data, _intent_classifier)
            if best_score > 0.5:
                return {"intent": best_intent, "confidence": best_score, "method": "embedding"}
        except Exception as exc:
            logger.exception("Embedding classification failed")

    # Fallback: keyword matching
    return _classify_with_keywords(text, intent_data)


def _load_intent_classifier():
    """Load a lightweight sentence embedding model for intent classification."""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
        logger.info("Loaded sentence-transformers for intent classification")
        return model
    except ImportError:
        logger.warning("sentence-transformers not installed. Using keyword fallback.")
        return None
    except Exception as exc:
        logger.exception("Failed to load intent classifier")
        return None


def _classify_with_embeddings(text: str, intent_data: dict, model) -> tuple[str, float]:
    """Classify text using sentence embeddings."""
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np

    intent_names = list(intent_data.keys())
    all_examples = []
    example_to_intent = {}

    for intent_name, examples in intent_data.items():
        for ex in examples:
            all_examples.append(ex)
            example_to_intent[len(all_examples) - 1] = intent_name

    if not all_examples:
        return "unknown", 0.0

    # Encode query and examples
    query_emb = model.encode([text], convert_to_numpy=True)
    example_embs = model.encode(all_examples, convert_to_numpy=True)

    # Compute similarities
    sims = cosine_similarity(query_emb, example_embs)[0]
    best_idx = int(np.argmax(sims))
    best_score = float(sims[best_idx])
    best_intent = example_to_intent.get(best_idx, "unknown")

    return best_intent, best_score


def _classify_with_keywords(text: str, intent_data: dict) -> dict[str, Any]:
    """Simple keyword-based intent classification fallback."""
    text_lower = text.lower()
    best_intent = "unknown"
    best_score = 0.0

    for intent_name, examples in intent_data.items():
        matches = sum(1 for ex in examples if ex.lower() in text_lower)
        if matches > 0:
            score = matches / len(examples)
            if score > best_score:
                best_score = score
                best_intent = intent_name

    return {"intent": best_intent, "confidence": best_score, "method": "keyword"}


def _generate_response(intent: str, asr_text: str, lang_code: str) -> str:
    """Generate a controlled medical response based on recognized intent."""
    responses = {
        "register_patient": {
            "en": "I can help you register a new patient. Please provide the patient's name, age, gender, and contact information.",
            "hi": "मैं नए रोगी को पंजीकृत करने में आपकी सहायता कर सकता हूँ। कृपया रोगी का नाम, आयु, लिंग और संपर्क जानकारी प्रदान करें।",
        },
        "start_screening": {
            "en": "To start an eye screening, please upload a retinal fundus image. The AI will analyze it and a doctor will review the result.",
            "hi": "आंखों की जांच शुरू करने के लिए, कृपया एक रेटिनल फंडस छवि अपलोड करें। AI इसका विश्लेषण करेगा और एक डॉक्टर परिणाम की समीक्षा करेगा।",
        },
        "explain_result": {
            "en": "I can explain your screening result. The AI prediction shows the estimated diabetic retinopathy stage. A doctor must confirm the final diagnosis.",
            "hi": "मैं आपकी स्क्रीनिंग परिणाम समझा सकता हूँ। AI पूर्वानुमान रेटिना छवि के आधार पर अनुमानित मधुमेह रेटिनोपैथी चरण दिखाता है। अंतिम निदान की पुष्टि डॉक्टर को करनी होगी।",
        },
        "next_steps": {
            "en": "Next steps: Wait for doctor review, then discuss treatment options with your ophthalmologist. Regular follow-up is important.",
            "hi": "अगले कदम: डॉक्टर की समीक्षा की प्रतीक्षा करें, फिर अपने नेत्र रोग विशेषज्ञ के साथ उपचार विकल्पों पर चर्चा करें। नियमित फॉलो-अप महत्वपूर्ण है।",
        },
        "speak_to_doctor": {
            "en": "I can help you request a doctor consultation. The screening result will be forwarded to a reviewing doctor.",
            "hi": "मैं आपको डॉक्टर परामर्श का अनुरोध करने में मदद कर सकता हूँ। स्क्रीनिंग परिणाम समीक्षा के लिए एक डॉक्टर को अग्रसारित किया जाएगा।",
        },
        "repeat": {
            "en": "I'll repeat that. Please listen carefully.",
            "hi": "मैं इसे दोहराता हूँ। कृपया ध्यान से सुनें।",
        },
        "change_language": {
            "en": "You can change the language using the language selector at any time.",
            "hi": "आप कभी भी भाषा चयनकर्ता का उपयोग करके भाषा बदल सकते हैं।",
        },
        "cannot_understand": {
            "en": "I'm sorry, I didn't understand that. Could you please rephrase or use the text input instead?",
            "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया इसे पुनः लिखें या टेक्स्ट इनपुट का उपयोग करें।",
        },
        "unknown": {
            "en": "I'm not sure I understood. You can ask about patient registration, screening, results, or speak to a doctor.",
            "hi": "मुझे यकीन नहीं है कि मैंने समझा। आप रोगी पंजीकरण, जांच, परिणाम, या डॉक्टर से बात करने के बारे में पूछ सकते हैं।",
        },
    }

    resp_dict = responses.get(intent, responses["unknown"])
    return resp_dict.get(lang_code, resp_dict.get("en", "I'm here to help. How can I assist you today?"))
