#!/usr/bin/env python3
"""Generate all 22 Indian language pack files for DR Vision AI."""
import json
from pathlib import Path

PACKS_DIR = Path("language_packs")

# Language definitions: code -> {native, script, english, whisper_code, tts_voice, family, region}
LANGS = {
    "en":  {"native": "English", "script": "Latin", "english": "English", "whisper": "en", "tts": "en_US-lessac-medium", "family": "Indo-European", "region": "Global"},
    "hi":  {"native": "हिन्दी", "script": "Devanagari", "english": "Hindi", "whisper": "hi", "tts": "hi_IN-...", "family": "Indo-European", "region": "India"},
    "bn":  {"native": "বাংলা", "script": "Bengali", "english": "Bengali", "whisper": "bn", "tts": "bn_BD-...", "family": "Indo-European", "region": "India/Bangladesh"},
    "te":  {"native": "తెలుగు", "script": "Telugu", "english": "Telugu", "whisper": "te", "tts": "te_IN-...", "family": "Dravidian", "region": "India"},
    "mr":  {"native": "मराठी", "script": "Devanagari", "english": "Marathi", "whisper": "mr", "tts": "mr_IN-...", "family": "Indo-European", "region": "India"},
    "ta":  {"native": "தமிழ்", "script": "Tamil", "english": "Tamil", "whisper": "ta", "tts": "ta_IN-...", "family": "Dravidian", "region": "India/Sri Lanka"},
    "gu":  {"native": "ગુજરાતી", "script": "Gujarati", "english": "Gujarati", "whisper": "gu", "tts": "gu_IN-...", "family": "Indo-European", "region": "India"},
    "kn":  {"native": "ಕನ್ನಡ", "script": "Kannada", "english": "Kannada", "whisper": "kn", "tts": "kn_IN-...", "family": "Dravidian", "region": "India"},
    "ml":  {"native": "മലയാളം", "script": "Malayalam", "english": "Malayalam", "whisper": "ml", "tts": "ml_IN-...", "family": "Dravidian", "region": "India"},
    "or":  {"native": "ଓଡ଼ିଆ", "script": "Odia", "english": "Odia", "whisper": "or", "tts": "or_IN-...", "family": "Indo-European", "region": "India"},
    "pa":  {"native": "ਪੰਜਾਬੀ", "script": "Gurmukhi", "english": "Punjabi", "whisper": "pa", "tts": "pa_IN-...", "family": "Indo-European", "region": "India/Pakistan"},
    "as":  {"native": "অসমীয়া", "script": "Bengali", "english": "Assamese", "whisper": "as", "tts": "as_IN-...", "family": "Indo-European", "region": "India"},
    "ur":  {"native": "اردو", "script": "Arabic", "english": "Urdu", "whisper": "ur", "tts": "ur_PK-...", "family": "Indo-European", "region": "India/Pakistan", "rtl": True},
    "sa":  {"native": "संस्कृतम्", "script": "Devanagari", "english": "Sanskrit", "whisper": "sa", "tts": "sa_IN-...", "family": "Indo-European", "region": "India"},
    "kok": {"native": "कोंकणी", "script": "Devanagari", "english": "Konkani", "whisper": "kok", "tts": "kok_IN-...", "family": "Indo-European", "region": "India"},
    "mni": {"native": "মৈতৈলোন্", "script": "Bengali", "english": "Manipuri (Meitei)", "whisper": "mni", "tts": "mni_IN-...", "family": "Sino-Tibetan", "region": "India"},
    "sd":  {"native": "سنڌي", "script": "Arabic", "english": "Sindhi", "whisper": "sd", "tts": "sd_PK-...", "family": "Indo-European", "region": "India/Pakistan", "rtl": True},
    "doi": {"native": "डोगरी", "script": "Devanagari", "english": "Dogri", "whisper": "doi", "tts": "doi_IN-...", "family": "Indo-European", "region": "India"},
    "ks":  {"native": "कॉशुर", "script": "Devanagari", "english": "Kashmiri", "whisper": "ks", "tts": "ks_IN-...", "family": "Indo-European", "region": "India"},
    "ne":  {"native": "नेपाली", "script": "Devanagari", "english": "Nepali", "whisper": "ne", "tts": "ne_NP-...", "family": "Indo-European", "region": "India/Nepal"},
    "sat": {"native": "ᱥᱟᱱᱛᱟᱲᱤ", "script": "Ol Chiki", "english": "Santali", "whisper": "sat", "tts": "sat_IN-...", "family": "Austroasiatic", "region": "India"},
    "ma":  {"native": "मैथिली", "script": "Devanagari", "english": "Maithili", "whisper": "ma", "tts": "ma_IN-...", "family": "Indo-European", "region": "India/Nepal"},
    "br":  {"native": "बोरो", "script": "Devanagari", "english": "Bodo", "whisper": "br", "tts": "br_IN-...", "family": "Sino-Tibetan", "region": "India"},
}

# UI translation keys that need to be in every language pack
UI_KEYS = {
    "nav": {
        "dashboard": "Dashboard", "patients": "Patients", "screenings": "Screenings",
        "reports": "Reports", "admin": "Administration", "staff": "Staff Desk",
        "help": "Help Centre", "logout": "Log out", "login": "Sign in",
        "search": "Search", "filter": "Filter", "menu": "Menu"
    },
    "common": {
        "appName": "DR Vision AI", "tagline": "Explainable AI for diabetic retinopathy screening",
        "loading": "Loading...", "save": "Save", "cancel": "Cancel", "confirm": "Confirm",
        "close": "Close", "back": "Back", "next": "Next", "view": "View",
        "viewAll": "View all", "edit": "Edit", "delete": "Delete", "download": "Download",
        "preview": "Preview", "email": "Email", "generate": "Generate", "refresh": "Refresh",
        "actions": "Actions", "status": "Status", "date": "Date", "yes": "Yes",
        "no": "No", "none": "None", "all": "All", "total": "Total", "optional": "optional",
        "searchPlaceholder": "Search by name, ID, phone or email",
        "noResults": "No matching records found", "error": "Error", "success": "Success",
        "warning": "Warning", "info": "Information", "print": "Print", "language": "Language",
        "poweredBy": "AI screening support — not a diagnosis", "notAvailable": "Not available",
        "seconds": "sec", "patient": "Patient", "name": "Name", "age": "Age",
        "gender": "Gender", "phone": "Phone", "doctor": "Doctor", "staff": "Staff",
        "admin": "Admin", "unknown": "Unknown",
        "somethingWrong": "Something went wrong. Please try again.",
        "tryAgain": "Try again", "backToDashboard": "Back to dashboard",
        "showing": "Showing", "of": "of", "results": "results",
        "previous": "Previous", "page": "Page", "copy": "Copy", "copied": "Copied",
    },
    "login": {
        "title": "Sign in to DR Vision AI",
        "subtitle": "Screening platform for doctors, staff and administrators.",
        "emailLabel": "Email address", "passwordLabel": "Password",
        "signIn": "Sign in", "signingIn": "Signing in...", "backHome": "Back to home",
        "securityNote": "Passwords are hashed with Argon2id. Sessions use signed JWT tokens.",
        "demoNote": "First run? Seeded accounts and setup steps are in docs/SETUP.md.",
        "noAccess": "No account yet? Ask your administrator to create one.",
        "demoQuickLogin": "Quick demo login",
        "btnAdminDemo": "Admin Demo", "btnStaffDemo": "Screening Staff Demo",
        "demoFilled": "Credentials filled",
        "roleAdmin": "Admin", "roleStaff": "Screening Staff",
        "demoWarning": "Seeded onboarding accounts only. Change these immediately after first sign-in.",
        "emailPlaceholder": "you@clinic.org",
        "signupTitle": "Create an account",
        "signupSubtitle": "Join DR Vision AI as a clinic administrator, doctor, or screening staff.",
        "nameLabel": "Full name", "namePlaceholder": "Jane Doe",
        "emailLabelSignup": "Email address", "emailPlaceholderSignup": "you@clinic.org",
        "passwordLabelSignup": "Password", "passwordPlaceholderSignup": "••••••••",
        "confirmPasswordLabel": "Confirm password", "confirmPasswordPlaceholder": "••••••••",
        "phoneLabel": "Phone (optional)", "phonePlaceholder": "+1 555-0123",
        "roleLabel": "Role", "roleDoctor": "Doctor",
        "signupButton": "Create account", "creatingAccount": "Creating account...",
        "signupSuccess": "Account created successfully. You can now sign in.",
        "signupError": "Registration failed",
        "duplicateEmail": "An account with this email already exists.",
        "passwordsDontMatch": "Passwords do not match.",
        "signInLink": "Already have an account? Sign in",
        "backToLogin": "Back to sign in",
    },
    "dashboard": {
        "title": "Dashboard", "subtitle": "Live view of screening activity across your clinic.",
        "welcome": "Welcome back",
        "totalPatients": "Registered patients", "totalScreenings": "Total screenings",
        "awaitingReview": "Awaiting doctor review", "reportsGenerated": "Reports generated",
        "drDistribution": "DR stage distribution", "monthlyScreenings": "Screenings — last 6 months",
        "recentScreenings": "Recent screenings", "recentPatients": "Recently registered patients",
        "quickActions": "Quick actions", "newScreening": "New AI screening",
        "addPatient": "Register a patient", "viewReports": "Open reports",
        "emptyTitle": "No screenings yet",
        "emptyDesc": "Register a patient and run the first AI screening to populate this dashboard.",
        "needsReview": "Needs review", "viewPatients": "View patients",
        "signInCredentials": "Sign-in credentials",
        "signInSubtitle": "Change these passwords after first login.",
        "credentialAdmin": "Administrator", "credentialStaff": "Screening staff",
        "credentialEmail": "Email", "credentialPassword": "Password",
    },
    "patients": {
        "title": "Patients", "subtitle": "Register patients and keep their screening history together.",
        "register": "Register patient", "searchPlaceholder": "Search name, patient ID, phone...",
        "allGenders": "All genders", "male": "Male", "female": "Female", "other": "Other",
        "name": "Full name", "age": "Age", "years": "years", "gender": "Gender",
        "phone": "Phone", "email": "Email", "address": "Address",
        "doctor": "Assigned doctor", "selectDoctor": "Select a doctor",
        "noDoctor": "No doctor assigned",
        "registerTitle": "Register a new patient",
        "registerSubtitle": "Only the patient's name is required. Other fields help with follow-up.",
        "editTitle": "Edit patient details", "patientIdLabel": "Patient ID",
        "screenings": "Screenings", "lastScreening": "Last screening",
        "never": "Never", "actions": "Actions", "empty": "No patients registered",
        "emptyDesc": "Register the first patient to begin screening.",
        "deleteTitle": "Delete patient?",
        "deleteText": "This permanently removes the patient record. Patients with screening history cannot be deleted.",
        "duplicate": "A patient with this name/phone already exists.",
        "created": "Patient registered.", "updated": "Patient updated.", "notFound": "Patient not found.",
        "patientCount": "patients", "newScreening": "New screening", "viewDetails": "Open record",
    },
    "screening": {
        "title": "New AI screening", "subtitle": "Upload a retinal fundus image and run the trained model.",
        "step1": "Select patient", "step2": "Upload image", "step3": "Run AI screening",
        "selectPatient": "Choose the patient", "searchPatients": "Search patient name or ID",
        "uploadTitle": "Retinal fundus image", "uploadHint": "Drag and drop the image here, or click to browse",
        "browse": "Browse files", "supported": "JPEG, JPG or PNG — up to 16 MB",
        "preview": "Image preview", "changeImage": "Change image", "uploaded": "Uploaded",
        "remove": "Remove image", "startAI": "Run AI screening",
        "starting": "Starting...", "uploadFirst": "Upload an image to continue.",
        "patientRequired": "Select a patient first.", "imageRequired": "Please upload a fundus image.",
        "qualityTitle": "Before you capture",
        "tip1": "Darken the room and ask the patient to look straight ahead.",
        "tip2": "Keep the optic disc and macula inside the circular field of view.",
        "tip3": "Avoid glare, eyelashes and motion blur; retake if the image is unclear.",
        "tip4": "One eye per image. Screen each eye separately when possible.",
        "secureNote": "Patient images are stored privately and require an authenticated staff session to view.",
        "patientSummary": "Patient", "runAgain": "Run another screening",
    },
    "results": {
        "title": "Screening result", "subtitle": "AI screening support - doctor review required",
        "explainToPatient": "Explain to patient", "generatePDF": "Generate PDF report",
        "pendingReview": "Pending doctor review",
        "notADiagnosis": "This is not a confirmed diagnosis. A qualified doctor must review this result.",
        "gradcamTitle": "Where the model looked",
        "gradcamDesc": "Coloured regions show where the model looked. They help see where the model focused, but do not confirm disease.",
        "aiPrediction": "AI prediction", "modelConfidence": "Model confidence",
        "classProbabilities": "Class probabilities",
        "patient": "Patient", "view": "View",
    },
    "reports": {
        "title": "Reports", "subtitle": "Generate, preview, download and email screening reports.",
        "generateTitle": "Generate a report", "listTitle": "Generated reports",
        "emptyDesc": "Generate a report from a completed screening.",
        "emailTitle": "Email report", "preview": "Preview", "download": "Download",
        "sendEmail": "Send email", "reportId": "Report ID", "patient": "Patient",
        "screening": "Screening", "generated": "Generated", "size": "Size", "actions": "Actions",
    },
    "admin": {
        "title": "Administration", "subtitle": "Accounts, audit trail and system configuration.",
        "usersTitle": "User accounts", "activityTitle": "Audit trail", "systemTitle": "System",
        "modelTitle": "AI model", "mailTitle": "Email (SMTP)", "healthTitle": "Health checks",
        "name": "Name", "email": "Email", "role": "Role", "active": "Active",
        "lastLogin": "Last login", "actions": "Actions",
    },
    "screening_results": {
        "no_dr": "No DR",
        "mild_npdr": "Mild NPDR",
        "moderate_npdr": "Moderate NPDR",
        "severe_npdr": "Severe NPDR",
        "proliferative_dr": "Proliferative DR",
    },
    "voice": {
        "assistant_title": "Voice Assistant",
        "listening": "Listening...",
        "processing": "Processing...",
        "speaking": "Speaking...",
        "speak_now": "Speak now",
        "repeat": "Repeat",
        "text_input": "Type your message",
        "microphone_permission": "Microphone permission required",
        "recognition_status": "Recognition status",
        "recognized": "Recognized:",
        "intent": "Intent:",
        "response": "Response:",
        "error_asr": "Speech recognition failed",
        "error_tts": "Text-to-speech failed",
        "error_intent": "Could not understand intent",
        "no_speech": "No speech detected",
        "language_switch": "Switch language",
        "doctor_referral": "Please consult a doctor",
        "not_diagnosis": "This is not a medical diagnosis",
    }
}

# Medical phrases that need translation in every language
MEDICAL_PHRASES = {
    "what_is_dr": {
        "en": "Diabetic retinopathy is a diabetes complication that affects the eyes. High blood sugar damages the small blood vessels at the back of the eye (retina).",
        "hi": "मधुमेह रेटिनोपैथी मधुमेह की एक जटिलता है जो आंखों को प्रभावित करती है। उच्च रक्त शर्करा आंख के पिछले हिस्से (रेटिना) में छोटी रक्त वाहिकाओं को नुकसान पहुंचाती है।",
    },
    "why_screen": {
        "en": "Regular screening can detect diabetic retinopathy before you notice any vision changes. Early detection helps prevent vision loss.",
        "hi": "नियमित जांच से मधुमेह रेटिनोपैथी का पता चल सकता है इससे पहले कि आप दृष्टि में कोई बदलाव नोटिस करें।早期发现 से दृष्टि हानि को रोकने में मदद मिलती है।",
    },
    "what_happens": {
        "en": "During screening, a photograph of the back of your eye is taken. An AI system examines the image and a doctor reviews the result.",
        "hi": "जांच के दौरान, आपकी आंख के पिछले हिस्से की एक तस्वीर ली जाती है। एक AI प्रणाली छवि की जांच करती है और एक डॉक्टर परिणाम की समीक्षा करता है।",
    },
    "retake_image": {
        "en": "The image may need to be retaken if it is blurry, has glare, or does not show the full retina clearly.",
        "hi": "अगर तस्वीर धुंधली है, उसमें चमक है, या रेटिना साफ दिखाई नहीं दे रहा है, तो तस्वीर फिर से ली जा सकती है।",
    },
    "dr_grades": {
        "en": "The five DR stages are: 0 No DR, 1 Mild NPDR, 2 Moderate NPDR, 3 Severe NPDR, 4 Proliferative DR. Higher stages need faster specialist review.",
        "hi": "DR के पांच चरण हैं: 0 No DR, 1 Mild NPDR, 2 Moderate NPDR, 3 Severe NPDR, 4 Proliferative DR. उच्च चरणों को विशेषज्ञ की तेजी से समीक्षा की आवश्यकता होती है।",
    },
    "ai_prediction_meaning": {
        "en": "The AI prediction is the model's estimate of your DR stage based on the retinal image. It is not a diagnosis — a doctor must confirm it.",
        "hi": "AI पूर्वानुमान मॉडल का रेटिना छवि के आधार पर आपके DR चरण का अनुमान है। यह निदान नहीं है — एक डॉक्टर को इसकी पुष्टि करनी चाहिए।",
    },
    "doctor_verification": {
        "en": "Doctor verification is important because only a qualified ophthalmologist can confirm the diagnosis and decide on treatment.",
        "hi": "डॉक्टर सत्यापन महत्वपूर्ण है क्योंकि केवल एक योग्य नेत्र रोग विशेषज्ञ निदान की पुष्टि कर सकता है और उपचार का निर्णय ले सकता है।",
    },
    "seek_medical_attention": {
        "en": "Seek immediate medical attention if you experience sudden vision loss, floaters, flashes of light, or severe eye pain.",
        "hi": "अगर अचानक दृष्टि हानि, फ्लोटर्स, प्रकाश की चमक, या गंभीर आंख दर्द हो तो तुरंत चिकित्सा सहायता लें।",
    },
}

# Intent recognition examples
INTENT_EXAMPLES = {
    "register_patient": {
        "en": ["I want to register", "register a patient", "new patient", "sign up", "create account"],
        "hi": ["रजिस्टर करना है", "रोगी पंजीकृत करें", "नया रोगी", "साइन अप", "खाता बनाएं"],
    },
    "start_screening": {
        "en": ["I want to start my eye screening", "start screening", "begin screening", "run AI screening"],
        "hi": ["अपनी आंखों की जांच शुरू करनी है", "जांच शुरू करें", "स्क्रीनिंग शुरू करें", "AI स्क्रीनिंग चलाएं"],
    },
    "explain_result": {
        "en": ["Please explain my result", "what does my result mean", "explain the AI result", "tell me about my screening"],
        "hi": ["कृपया मेरा परिणाम समझाएं", "मेरा परिणाम क्या मतलब है", "AI परिणाम समझाएं", "मेरी स्क्रीनिंग के बारे में बताएं"],
    },
    "next_steps": {
        "en": ["What should I do next?", "next steps", "what now", "what happens after"],
        "hi": ["अब मुझे क्या करना चाहिए?", "अगले कदम", "अब क्या", "इसके बाद क्या होता है"],
    },
    "speak_to_doctor": {
        "en": ["I want to speak to a doctor", "talk to doctor", "consult doctor", "doctor referral"],
        "hi": ["डॉक्टर से बात करनी है", "डॉक्टर से बात करें", "डॉक्टर से परामर्श", "डॉक्टर रेफरल"],
    },
    "repeat": {
        "en": ["Please repeat that", "say again", "repeat", "say it again"],
        "hi": ["कृपया दोहराएं", "फिर से कहें", "दोहराना", "फिर से कहिए"],
    },
    "change_language": {
        "en": ["Change my language", "switch language", "change language", "different language"],
        "hi": ["अपनी भाषा बदलें", "भाषा बदलें", "भाषा स्विच करें", "अलग भाषा"],
    },
    "cannot_understand": {
        "en": ["I cannot understand the instructions", "I don't understand", "confused", "help me understand"],
        "hi": ["मुझे निर्देश समझ नहीं आ रहे हैं", "मुझे समझ नहीं आ रहा है", "घबराहट", "मुझे समझने में मदद करें"],
    },
}

# ASR config per language
ASR_CONFIGS = {
    "en": {"model": "whisper-tiny", "lang_code": "en", "cpu_optimized": True},
    "hi": {"model": "whisper-tiny", "lang_code": "hi", "cpu_optimized": True},
    # ... more languages
}

# TTS config per language
TTS_CONFIGS = {
    "en": {"voice": "en_US-lessac-medium", "engine": "piper"},
    "hi": {"voice": "hi_IN-...", "engine": "piper"},
}

def create_language_pack(code: str, info: dict):
    """Create all files for a single language pack."""
    pack_dir = PACKS_DIR / code
    pack_dir.mkdir(parents=True, exist_ok=True)

    # metadata.json
    metadata = {
        "code": code,
        "name": info["english"],
        "native": info["native"],
        "script": info["script"],
        "family": info["family"],
        "region": info["region"],
        "asr_model": "whisper-tiny",
        "asr_lang_code": info["whisper"],
        "tts_voice": info["tts"],
        "tts_available": False,  # Will be set True when actual TTS voice is available
        "script_font": "Noto Sans",
        "rtl": info.get("rtl", False),
        "notes": f"{info['english']} language pack for DR Vision AI.",
    }
    with open(pack_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    # ui.json - use English as fallback for missing translations
    ui = {}
    for section, keys in UI_KEYS.items():
        ui[section] = {}
        for key, default_val in keys.items():
            ui[section][key] = default_val  # English default; translators should update
    with open(pack_dir / "ui.json", "w", encoding="utf-8") as f:
        json.dump(ui, f, ensure_ascii=False, indent=2)

    # medical.json
    medical = {}
    for key, translations in MEDICAL_PHRASES.items():
        medical[key] = translations.get(code, translations.get("en", ""))
    with open(pack_dir / "medical.json", "w", encoding="utf-8") as f:
        json.dump(medical, f, ensure_ascii=False, indent=2)

    # intent.json
    intent = {}
    for intent_key, examples in INTENT_EXAMPLES.items():
        intent[intent_key] = examples.get(code, examples.get("en", []))
    with open(pack_dir / "intent.json", "w", encoding="utf-8") as f:
        json.dump(intent, f, ensure_ascii=False, indent=2)

    # asr_config.json
    asr_config = {
        "model": "whisper-tiny",
        "lang_code": info["whisper"],
        "cpu_optimized": True,
        "note": f"Whisper multilingual tiny model for {info['english']}. Actual ASR support depends on model availability.",
    }
    with open(pack_dir / "asr_config.json", "w", encoding="utf-8") as f:
        json.dump(asr_config, f, ensure_ascii=False, indent=2)

    # tts_config.json
    tts_config = {
        "voice": info["tts"],
        "engine": "piper",
        "available": False,
        "note": f"Piper TTS voice for {info['english']}. Install piper-tts voice files separately.",
    }
    with open(pack_dir / "tts_config.json", "w", encoding="utf-8") as f:
        json.dump(tts_config, f, ensure_ascii=False, indent=2)

    print(f"Created language pack: {code} ({info['english']})")


def main():
    for code, info in LANGS.items():
        create_language_pack(code, info)
    print(f"\nCreated {len(LANGS)} language packs in {PACKS_DIR}")


if __name__ == "__main__":
    main()
