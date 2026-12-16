"""Patient education and staff-assistance guidance content (Stage 4).

All patient-facing wording lives here in one place so it can later be moved
behind the multilingual layer without touching the API or the UI.

Design rules honoured by this module:
  * Plain English, short sentences, no medical jargon without an explanation.
  * The AI screening result is NEVER presented as a confirmed diagnosis.
  * Nothing here prescribes medication or treatment. The only clinical
    instructions that ever reach a patient are the ones a doctor explicitly
    recorded and approved.
  * Warning signs are always shown, because they apply to every outcome.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Phase A — Before the eye screening (patient preparation)
# ---------------------------------------------------------------------------
PREPARATION_INTRO = (
    "Please read or listen to these points before the eye photograph is taken. "
    "The staff member will explain them to you in your preferred language."
)

PREPARATION_POINTS = [
    {
        "id": "why",
        "title": "Why is this eye check important?",
        "body": (
            "Diabetes can harm the small blood vessels at the back of the eye. This is "
            "called diabetic retinopathy. It often starts silently, and if it is not "
            "found early it can damage the eyesight. A simple photograph of the retina "
            "helps us find these changes early."
        ),
    },
    {
        "id": "how",
        "title": "How does diabetes affect the eyes?",
        "body": (
            "High blood sugar over many years can make tiny blood vessels in the retina "
            "leak or grow in a way that harms vision. The person may feel nothing at "
            "first. This is why the check matters even when the eyes feel normal."
        ),
    },
    {
        "id": "regular",
        "title": "Why check even without symptoms?",
        "body": (
            "Damage to the retina often starts before any change in vision is noticed. "
            "Regular eye examinations help find it early, when it is easier to treat. "
            "Please keep your scheduled diabetes and eye check-ups."
        ),
    },
    {
        "id": "procedure",
        "title": "What happens during the retinal photograph?",
        "body": (
            "You will sit in front of a special camera. The staff member will place "
            "your chin on a rest and ask you to look at a light. The camera takes a "
            "few photographs of the back of your eye. The process is painless and "
            "usually takes only a few minutes."
        ),
    },
    {
        "id": "dilation",
        "title": "Will my pupil be dilated?",
        "body": (
            "This depends on the type of screening being done. For a retinal "
            "photograph the pupil usually does not need to be dilated. For a fuller "
            "eye examination drops may be used to widen the pupil, and they can make "
            "vision blurry and sensitive to light for a few hours. The staff member "
            "will tell you which applies today."
        ),
    },
    {
        "id": "tell",
        "title": "What should you tell the staff before the test?",
        "body": (
            "Please tell the staff if you have had any of the following: an eye "
            "operation or laser treatment, an eye injury, very poor vision in one eye, "
            "cataract or a cloudy lens, an allergy to eye drops, dizziness, or if you "
            "feel unwell today. Also tell them if you have ever had trouble with a "
            "previous camera or bright light."
        ),
    },
]

# ---------------------------------------------------------------------------
# Phase B — During the screening (staff assistance)
# ---------------------------------------------------------------------------
PROCEDURE_INTRO = (
    "Staff guide the patient through the following steps. Explain each step in the "
    "patient's preferred language and tick the checklist only after it is done."
)

PROCEDURE_STEPS = [
    {
        "id": "sit",
        "title": "Ask the patient to sit comfortably",
        "body": (
            "Make sure the patient is seated at the camera in a comfortable, upright "
            "position. Offer support for anyone who has difficulty sitting or "
            "balancing."
        ),
    },
    {
        "id": "explain",
        "title": "Explain the retinal camera procedure",
        "body": (
            "Tell the patient a photograph of the back of the eye will be taken, that "
            "the camera will flash, that the flash is harmless, and that the whole "
            "process takes only a few minutes."
        ),
    },
    {
        "id": "position",
        "title": "Guide the chin and forehead position",
        "body": (
            "Ask the patient to place their chin on the chin rest and their forehead "
            "against the forehead band. Explain that this helps the camera focus and "
            "keeps the picture sharp."
        ),
    },
    {
        "id": "fixation",
        "title": "Ask the patient to look at the fixation target",
        "body": (
            "Ask the patient to look at the small light or marker inside the camera. "
            "Keep the target clearly visible so the patient knows where to look."
        ),
    },
    {
        "id": "still",
        "title": "Explain that the patient should remain still",
        "body": (
            "Ask the patient to hold still and avoid blinking during the capture. "
            "Reassure them that the staff member will tell them exactly when to blink."
        ),
    },
    {
        "id": "capture",
        "title": "Capture the retinal image",
        "body": (
            "Take the image and confirm that the retina is centred and in focus. "
            "Check that both eyes are covered when the screening requires it."
        ),
    },
    {
        "id": "quality",
        "title": "Check the image quality",
        "body": (
            "Review the captured image on screen. Check that the optic disc and the "
            "retinal vessels are visible and that the image is not blurred, too dark "
            "or too bright."
        ),
    },
    {
        "id": "repeat",
        "title": "Repeat the capture if the image is unclear or ungradable",
        "body": (
            "If the image is unclear, adjust the position, re-explain the procedure "
            "and capture again. If the image is still ungradable, record that a "
            "recapture is required and explain to the patient that a specialist "
            "examination may be needed."
        ),
    },
]

# ---------------------------------------------------------------------------
# Phase C — After the screening (patient-friendly guidance by outcome)
# ---------------------------------------------------------------------------
WARNING_SIGNS_TITLE = "Seek urgent eye care straight away if you notice:"
WARNING_SIGNS = [
    "Sudden loss of vision, or a sudden drop in how well you see.",
    "New floaters (dark spots or threads) that appear suddenly.",
    "Flashes of light in your vision.",
    "A curtain or shadow covering part of your view.",
    "Eye pain, redness or discharge that is new or getting worse.",
]

NOT_A_DIAGNOSIS = (
    "This is an AI screening result. It is a support tool for your health worker, "
    "not a diagnosis. A qualified doctor must look at the result and confirm what "
    "it means before any conclusion is made."
)

URGENCY_LOW = "routine"
URGENCY_SOON = "soon"
URGENCY_URGENT = "urgent"

# Outcome keys
OUTCOME_NO_DR = "no_dr"
OUTCOME_MILD_MODERATE = "mild_moderate"
OUTCOME_SEVERE_PROLIFERATIVE = "severe_proliferative"
OUTCOME_UNGRADABLE = "ungradable"
OUTCOME_NO_PREDICTION = "no_prediction"
OUTCOME_PENDING_REVIEW = "pending_review"


def _doctor_follow_up(guidance) -> list[str]:
    """Only ever return instructions a doctor explicitly recorded."""
    if guidance is None:
        return []
    out = []
    if guidance.follow_up_instructions:
        out.append(guidance.follow_up_instructions)
    if guidance.referral_recommended and guidance.referral_notes:
        out.append(guidance.referral_notes)
    return out


def outcome_guidance(screening, prediction, guidance=None) -> dict:
    """Build the post-screening guidance for one screening.

    ``guidance`` is the doctor-authored :class:`TreatmentGuidance` row, or
    ``None``. When it is ``None`` no clinical instruction is produced at all —
    only the generic explanation and the doctor's absence are stated.
    """
    quality = (prediction.image_quality_status if prediction else None) or ""
    grade = prediction.predicted_class if prediction else None
    review_status = screening.review_status if screening else "pending"
    doctor_lines = _doctor_follow_up(guidance)

    if quality == "ungradable":
        key = OUTCOME_UNGRADABLE
        headline = "The picture was not clear enough to grade"
        meaning = (
            "The camera image could not be read clearly enough to check the retina. "
            "This does not mean anything is wrong with your eyes — it means we need "
            "a better picture or an examination by an eye specialist."
        )
        urgency = URGENCY_SOON
        generic_next = [
            "The staff member will arrange another photograph, if possible.",
            "If the image cannot be repeated, ask for an appointment with an eye specialist.",
        ]
    elif prediction is None or grade is None:
        key = OUTCOME_NO_PREDICTION
        headline = "The screening result is not ready yet"
        meaning = (
            "The photograph was taken but the screening result has not been produced "
            "yet. Your health worker will tell you when it is ready."
        )
        urgency = URGENCY_LOW
        generic_next = [
            "Wait for the screening result to be prepared.",
            "Ask your health worker if you have any questions in the meantime.",
        ]
    elif grade == 0:
        key = OUTCOME_NO_DR
        headline = "No signs of diabetic retinopathy were seen in this screening"
        meaning = (
            "In this photograph, the screening did not spot the usual changes of "
            "diabetic retinopathy. This is a good result for today, but it does not "
            "cancel your regular diabetes care or your routine eye check-ups."
        )
        urgency = URGENCY_LOW
        generic_next = [
            "Keep your regular diabetes check-ups and blood sugar control.",
            "Keep your scheduled eye screening — it is usually repeated every year or as advised.",
            "Ask your health worker how often you should return.",
        ]
    elif grade in (1, 2):
        key = OUTCOME_MILD_MODERATE
        headline = "Some early retinal changes were seen in this screening"
        meaning = (
            "The screening found changes that can be linked to diabetes in the retina. "
            "This is not yet a diagnosis. A doctor should review the picture and "
            "decide the follow-up plan with you."
        )
        urgency = URGENCY_SOON
        generic_next = [
            "Arrange a review with an eye specialist as advised by the doctor.",
            "Keep your blood sugar and blood pressure well controlled.",
            "Ask the doctor how often your eyes should be checked from now on.",
        ]
    else:
        key = OUTCOME_SEVERE_PROLIFERATIVE
        headline = "The screening found changes that need prompt medical review"
        meaning = (
            "The screening found more significant changes in the retina. This is not a "
            "diagnosis and it does not mean you will lose your sight, but it does need "
            "prompt review by an eye specialist. Please do not wait for a routine "
            "appointment."
        )
        urgency = URGENCY_URGENT
        generic_next = [
            "Ask for a prompt appointment with an ophthalmologist (eye specialist).",
            "If an appointment cannot be given quickly, tell the staff today.",
            "Keep your diabetes treatment and blood sugar control strictly.",
        ]

    if review_status in ("pending", "in_progress"):
        verification = (
            "A doctor has not finished reviewing this result yet. The explanation "
            "above is only the AI screening output."
        )
    else:
        verification = (
            "A doctor has reviewed this screening. Follow the advice they gave you "
            "alongside anything written above."
        )

    next_steps = list(generic_next)
    if doctor_lines:
        next_steps.append("Advice from the doctor who reviewed your screening:")
        next_steps.extend(doctor_lines)

    return {
        "key": key,
        "headline": headline,
        "meaning": meaning,
        "whyDoctorVerification": verification,
        "nextSteps": next_steps,
        "urgency": urgency,
        "doctorGuidanceRecorded": bool(doctor_lines),
        "reviewStatus": review_status,
        "notADiagnosis": NOT_A_DIAGNOSIS,
        "warningSignsTitle": WARNING_SIGNS_TITLE,
        "warningSigns": list(WARNING_SIGNS),
    }
