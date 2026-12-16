"""Premium PDF report generation with ReportLab (DR Vision AI).

Multi-section, professional medical screening report with:
  - Clean clinical design: white background, restrained navy & teal accents
  - Patient + screening information sections
  - Original fundus image + Grad-CAM visualization (aspect-ratio preserved)
  - AI classification result with five-class probability table + visual bars
  - Image quality assessment
  - Model information
  - Doctor review section (pending / reviewed states)
  - Medical disclaimer
  - Professional page headers and footers with page numbers

All table cell text is rendered through Paragraph objects so inline
markup (e.g. <b>) is interpreted correctly — no literal HTML tags leak
into the output.
"""

import io
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle,
    KeepTogether, Flowable, PageBreak,
)

from app.config import Config
from app.db import db
from app.models import Report, Screening, User
from app.utils.security import generate_id

PAGE_SIZE = A4
MARGIN = 0.7 * inch
CONTENT_WIDTH = A4[0] - 2 * MARGIN  # usable width inside margins

# ---------------------------------------------------------------------------
# Colour palette — white background, restrained navy / teal accents
# ---------------------------------------------------------------------------
NAVY = colors.Color(0.11, 0.19, 0.32)        # deep navy — headings, rules
NAVY_LIGHT = colors.Color(0.20, 0.30, 0.48)  # lighter navy — sub-headings
TEAL = colors.Color(0.08, 0.55, 0.65)        # teal accent
TEAL_LIGHT = colors.Color(0.90, 0.97, 0.98)  # pale teal background
INK = colors.Color(0.18, 0.22, 0.28)         # body text (near-black)
MUTED = colors.Color(0.55, 0.60, 0.66)       # secondary text
RULE = colors.Color(0xcc, 0xd1, 0xd6)        # light border
PANEL_BG = colors.Color(0.96, 0.97, 0.98)    # light panel background
PANEL_BORDER = colors.Color(0xe3, 0xe8, 0xec)

DR_STAGE_COLORS = {
    0: colors.Color(0.16, 0.65, 0.35),   # green — No DR
    1: colors.Color(0.95, 0.75, 0.15),   # yellow — mild
    2: colors.Color(0.95, 0.55, 0.15),   # orange — moderate
    3: colors.Color(0.95, 0.40, 0.15),   # red-orange — severe
    4: colors.Color(0.85, 0.18, 0.25),   # red — proliferative
}

# ---------------------------------------------------------------------------
# Stage 4 — review status presentation
#
# The same six labels are used in the patient record, the screening history
# and every report section, so a reviewer never sees two different names for
# the same state.
# ---------------------------------------------------------------------------
REVIEW_STATUS_LABELS = {
    "pending": "Pending Doctor Review",
    "in_progress": "Under Review",
    "confirmed": "Confirmed by Doctor",
    "modified": "Modified by Doctor",
    "rejected": "Rejected by Doctor",
    "recapture_required": "Recapture Required",
}

REVIEW_STATUS_COLORS = {
    "pending": colors.Color(0.85, 0.60, 0.10),
    "in_progress": colors.Color(0.31, 0.55, 0.86),
    "confirmed": TEAL,
    "modified": colors.Color(0.55, 0.40, 0.86),
    "rejected": colors.Color(0.80, 0.20, 0.24),
    "recapture_required": colors.Color(0.90, 0.45, 0.10),
}

DR_STAGE_DESCRIPTIONS = {
    0: "No signs of diabetic retinopathy were identified by the AI model.",
    1: "The image may show early changes associated with diabetic retinopathy.",
    2: "Changes consistent with moderate diabetic retinopathy were detected.",
    3: "More advanced retinal changes consistent with severe diabetic retinopathy.",
    4: "The screening suggests possible advanced diabetic retinal changes.",
}

DISCLAIMER_TEXT = (
    "IMPORTANT MEDICAL DISCLAIMER: This document is an AI-generated screening support "
    "report. It is NOT a clinical diagnosis or medical opinion. The AI prediction is a "
    "screening tool to assist healthcare providers and must always be verified by a "
    "qualified ophthalmologist before any treatment decision is made. Recommendations in "
    "this report are based on model output only and do not constitute clinical guidance."
)

# ---------------------------------------------------------------------------
# Centralized report labels (keeps text in one place for future i18n)
# ---------------------------------------------------------------------------
LABELS = {
    "app_name": "DR Vision AI",
    "app_tagline": "Explainable AI for Diabetic Retinopathy Screening",
    "report_title": "SCREENING REPORT",
    "patient_section": "PATIENT INFORMATION",
    "screening_section": "SCREENING INFORMATION",
    "image_section": "ORIGINAL FUNDUS IMAGE",
    "gradcam_section": "AI EXPLAINABILITY — GRAD-CAM VISUALIZATION",
    "classification_section": "AI CLASSIFICATION RESULT",
    "probability_section": "FIVE-CLASS PROBABILITY DISTRIBUTION",
    "quality_section": "IMAGE QUALITY ASSESSMENT",
    "model_section": "MODEL INFORMATION",
    "review_section": "DOCTOR REVIEW",
    "disclaimer_section": "LIMITATIONS AND MEDICAL DISCLAIMER",
    # Field labels
    "patient_id": "Patient ID",
    "patient_name": "Name",
    "patient_age": "Age",
    "patient_gender": "Gender",
    "patient_phone": "Phone",
    "patient_email": "Email",
    "screening_id": "Screening ID",
    "screening_date": "Screening Date",
    "image_dimensions": "Image Dimensions",
    "image_file": "Image File",
    "predicted_class": "Predicted DR Class",
    "predicted_grade": "DR Grade",
    "predicted_grade_name": "DR Grade Name",
    "confidence": "Confidence",
    "class_name": "Class",
    "probability": "Probability",
    "quality_status": "Overall Status",
    "blur_score": "Blur Score (higher = sharper)",
    "model_name": "Model Name",
    "model_version": "Model Version",
    "model_architecture": "Architecture",
    "processing_device": "Device",
    # Doctor review
    "review_pending": "No doctor review has been recorded for this screening yet.",
    "review_status": "Review Status",
    "review_doctor": "Reviewing Doctor",
    "reviewed_at": "Reviewed At",
    "clinical_observations": "Clinical Observations",
    "doctor_confirmed": "Doctor-Confirmed Assessment",
    "doctor_recommendations": "Doctor Recommendations",
    "review_notes": "Review Notes",
    "doctor_grade": "Doctor-Assigned DR Grade",
    "ai_predicted_grade": "AI Screening Result",
    "treatment_guidance": "Approved Treatment Guidance",
    "follow_up_instructions": "Follow-Up Instructions",
    "follow_up_date": "Follow-Up Date",
    "referral_recommended": "Referral Recommended",
    "referral_notes": "Referral Notes",
    "treatment_plan": "Treatment Plan",
    "recommended_next_steps": "Recommended Next Steps",
    "clinical_assessment": "Clinical Assessment",
    "guidance_approved_by": "Guidance Approved By",
    "guidance_approved_at": "Guidance Approved At",
    "staff_guidance": "Patient Guidance Record",
    "staff_explained": "Explained By Staff Member",
    "staff_explained_at": "Explanation Recorded At",
    "staff_checklist": "Guidance Checklist",
    # Value placeholders
    "not_available": "—",
    "not_yet_reviewed": "Not yet reviewed",
    "no_record": "Not recorded",
    "yes": "Yes",
    "no": "No",
    # Generic
    "generated": "Generated",
    "page": "Page",
    "of": "of",
    "confidential": "Confidential — medical screening report",
}

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------


def build_styles():
    """Return a dict of ParagraphStyle objects for the report."""
    return {
        "brand": ParagraphStyle(
            "Brand", fontName="Helvetica-Bold", fontSize=17, leading=21,
            textColor=NAVY, spaceAfter=2,
        ),
        "brand_sub": ParagraphStyle(
            "BrandSub", fontName="Helvetica", fontSize=9, leading=12,
            textColor=MUTED, spaceAfter=0,
        ),
        "report_title": ParagraphStyle(
            "ReportTitle", fontName="Helvetica-Bold", fontSize=15, leading=19,
            textColor=TEAL, spaceAfter=4, alignment=0,
        ),
        "section_h1": ParagraphStyle(
            "SectionH1", fontName="Helvetica-Bold", fontSize=11.5, leading=15,
            textColor=NAVY, spaceBefore=0, spaceAfter=6,
        ),
        "section_h2": ParagraphStyle(
            "SectionH2", fontName="Helvetica-Bold", fontSize=9.5, leading=13,
            textColor=TEAL, spaceBefore=8, spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "Body", fontName="Helvetica", fontSize=9.5, leading=13,
            textColor=INK, spaceAfter=4, alignment=0,
        ),
        "body_small": ParagraphStyle(
            "BodySmall", fontName="Helvetica", fontSize=8.5, leading=11.5,
            textColor=MUTED, spaceAfter=3, alignment=0,
        ),
        "label": ParagraphStyle(
            "Label", fontName="Helvetica-Bold", fontSize=9, leading=12,
            textColor=INK,
        ),
        "value": ParagraphStyle(
            "Value", fontName="Helvetica", fontSize=9, leading=12,
            textColor=INK,
        ),
        "prediction": ParagraphStyle(
            "Prediction", fontName="Helvetica-Bold", fontSize=13, leading=17,
            textColor=INK, spaceAfter=2,
        ),
        "description": ParagraphStyle(
            "Description", fontName="Helvetica", fontSize=9, leading=12.5,
            textColor=MUTED, spaceAfter=6,
        ),
        "table_header": ParagraphStyle(
            "TableHeader", fontName="Helvetica-Bold", fontSize=8.5, leading=11,
            textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "TableCell", fontName="Helvetica", fontSize=8.5, leading=11,
            textColor=INK,
        ),
        "table_cell_bold": ParagraphStyle(
            "TableCellBold", fontName="Helvetica-Bold", fontSize=8.5, leading=11,
            textColor=INK,
        ),
        "disclaimer": ParagraphStyle(
            "Disclaimer", fontName="Helvetica", fontSize=8, leading=11,
            textColor=MUTED, spaceAfter=0,
        ),
        "footer": ParagraphStyle(
            "Footer", fontName="Helvetica", fontSize=7.5, leading=10,
            textColor=MUTED, alignment=0,
        ),
    }


# ---------------------------------------------------------------------------
# Page decorations (header + footer)
# ---------------------------------------------------------------------------


def draw_page_decorations(canv, doc, meta=None, total_pages=1):
    """Draw a clean clinical header and footer on every page."""
    meta = meta or {}
    w, h = PAGE_SIZE
    canv.saveState()

    # ---- Header ----
    canv.setFillColor(NAVY)
    canv.rect(0, h - 46, w, 46, stroke=0, fill=1)
    canv.setFillColor(colors.white)
    canv.setFont("Helvetica-Bold", 10)
    canv.drawString(MARGIN, h - 26, LABELS["app_name"])
    canv.setFont("Helvetica", 7.5)
    canv.drawString(MARGIN, h - 38, LABELS["app_tagline"])
    canv.setFont("Helvetica", 7.5)
    canv.drawRightString(w - MARGIN, h - 26, f'{LABELS["report_title"]} — {meta.get("reportId", "—")}')
    canv.setFont("Helvetica", 7)
    canv.setFillColor(colors.Color(0.75, 0.80, 0.88))
    canv.drawRightString(w - MARGIN, h - 38, f'{LABELS["generated"]}: {meta.get("generatedAt", "—")}')

    # thin accent rule under header
    canv.setFillColor(TEAL)
    canv.rect(0, h - 47, w, 1, stroke=0, fill=1)

    # ---- Footer ----
    canv.setFillColor(NAVY)
    canv.rect(0, 0, w, 30, stroke=0, fill=1)
    canv.setFillColor(colors.Color(0.70, 0.76, 0.84))
    canv.setFont("Helvetica", 7.5)
    canv.drawString(MARGIN, 13, LABELS["confidential"])
    canv.drawRightString(
        w - MARGIN, 13,
        f'{LABELS["page"]} {canv.getPageNumber()} {LABELS["of"]} {total_pages}',
    )

    canv.restoreState()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _embed_image(path, max_width=3.25 * inch, max_height=2.9 * inch):
    """Load an image, preserving aspect ratio, bounded by max_width/max_height."""
    if not path or not Path(path).exists():
        return None
    try:
        reader = ImageReader(path)
        iw, ih = reader.getSize()
        if not iw or not ih:
            return None
        scale = min(max_width / float(iw), max_height / float(ih), 1.0)
        draw_w = iw * scale
        draw_h = ih * scale
        img = Image(path, width=draw_w, height=draw_h)
        return img
    except Exception:  # noqa: BLE001
        return None


def _format_prob(value):
    return f"{value * 100:.1f}%"


class ProbabilityBar(Flowable):
    """A simple horizontal probability bar drawn directly on the canvas.

    Used for the five-class probability visual representation. The filled
    portion uses the class colour; the remainder is a light track.
    """

    def __init__(self, fraction, color, width=1.8 * inch, height=9, track=PANEL_BG):
        super().__init__()
        self.fraction = max(0.0, min(1.0, float(fraction or 0.0)))
        self.color = color
        self.width = width
        self.height = height
        self.track = track

    def wrap(self, availWidth, availHeight):
        self.width = min(self.width, availWidth)
        return (self.width, self.height)

    def draw(self):
        canv = self.canv
        canv.saveState()
        # track
        canv.setFillColor(self.track)
        canv.setStrokeColor(RULE)
        canv.setLineWidth(0.4)
        canv.rect(0, 0, self.width, self.height, stroke=1, fill=1)
        # filled portion
        fill_w = self.width * self.fraction
        if fill_w > 0:
            canv.setFillColor(self.color)
            canv.setStrokeColor(self.color)
            canv.rect(0, 0, fill_w, self.height, stroke=0, fill=1)
        canv.restoreState()


def _kv_table(rows, styles, label_w=1.7 * inch, value_w=None):
    """Build a two-column key/value table where every cell is a Paragraph.

    ``None`` values are rendered as the "not available" placeholder instead of
    crashing ReportLab — a missing field must never break a clinical report.
    """
    if value_w is None:
        value_w = CONTENT_WIDTH - label_w
    data = [
        [Paragraph(str(k), styles["label"]),
         Paragraph(str(v) if v is not None else LABELS["not_available"], styles["value"])]
        for k, v in rows
    ]
    t = Table(data, colWidths=[label_w, value_w], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, RULE),
        ("LINEBELOW", (0, -1), (-1, -1), 0, colors.white),
    ]))
    return t


# ---------------------------------------------------------------------------
# Flowable builder
# ---------------------------------------------------------------------------


def build_report_flowables(screening, prediction, patient, doctor_review=None, st=None,
                           treatment_guidance=None, guidance_record=None):
    """Build the list of platypus flowables for the report."""
    from datetime import datetime

    s = st or build_styles()
    flow = []

    # ===== Title block =====
    # The page header band already carries the product name and tagline,
    # so the body opens directly with the document title.
    flow.append(Paragraph(LABELS["report_title"], s["report_title"]))
    flow.append(Spacer(0, 9))

    # ===== Patient Information =====
    patient_rows = [
        (LABELS["patient_id"], patient.patient_id if patient else LABELS["not_available"]),
        (LABELS["patient_name"], patient.name if patient else LABELS["not_available"]),
        (LABELS["patient_age"],
         str(patient.age) if patient and patient.age else LABELS["not_available"]),
        (LABELS["patient_gender"], patient.gender or LABELS["not_available"]),
        (LABELS["patient_phone"], patient.phone or LABELS["not_available"]),
        (LABELS["patient_email"], patient.email or LABELS["not_available"]),
    ]
    flow.append(KeepTogether([
        Paragraph(LABELS["patient_section"], s["section_h1"]),
        _kv_table(patient_rows, s),
    ]))
    flow.append(Spacer(0, 10))

    # ===== Screening Information =====
    screening_date = "—"
    if screening and screening.screening_date:
        screening_date = screening.screening_date.strftime("%B %d, %Y at %I:%M %p")
    screening_rows = [
        (LABELS["screening_id"], screening.screening_id if screening else LABELS["not_available"]),
        (LABELS["screening_date"], screening_date),
        (LABELS["image_dimensions"],
         f"{screening.image_width} x {screening.image_height}"
         if screening and screening.image_width else LABELS["not_available"]),
        (LABELS["image_file"], screening.original_filename or LABELS["not_available"]),
    ]
    flow.append(KeepTogether([
        Paragraph(LABELS["screening_section"], s["section_h1"]),
        _kv_table(screening_rows, s),
    ]))
    flow.append(Spacer(0, 10))

    # ===== Original Fundus Image + Grad-CAM comparison =====
    # The original image and its Grad-CAM overlay are shown side by side so a
    # clinician can compare the source image with the model's attention map.
    # Both share identical dimensions and are rendered at the same scale.
    img = _embed_image(screening.image_path if screening else None)
    gcam = _embed_image(screening.gradcam_path if screening else None)

    col_w = (CONTENT_WIDTH - 0.35 * inch) / 2.0

    original_cell = [Paragraph(LABELS["image_section"], s["section_h2"])]
    if img:
        original_cell.append(img)
    else:
        original_cell.append(Paragraph("Original fundus image not available.", s["body_small"]))

    gradcam_cell = [Paragraph(LABELS["gradcam_section"], s["section_h2"])]
    if gcam:
        gradcam_cell.append(gcam)
    else:
        gradcam_cell.append(Paragraph("Grad-CAM heatmap not available.", s["body_small"]))

    compare_table = Table(
        [[original_cell, gradcam_cell]],
        colWidths=[col_w, col_w],
        hAlign="LEFT",
    )
    compare_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LINEAFTER", (0, 0), (0, 0), 0.5, RULE),
        ("RIGHTPADDING", (0, 0), (0, 0), 0.18 * inch),
        ("LEFTPADDING", (1, 0), (1, 0), 0.18 * inch),
    ]))
    flow.append(compare_table)
    flow.append(Spacer(0, 8))

    flow.append(Paragraph(
        "<b>How to read the Grad-CAM overlay:</b> the coloured regions show the areas of "
        "the retinal image that influenced the AI model's prediction. They help understand "
        "where the model focused its attention; they do not independently confirm the "
        "presence of disease.",
        s["body"],
    ))
    flow.append(Spacer(0, 4))

    # ===== Image Quality Assessment =====
    # Kept beside the imaging block: both describe the source image.
    quality = (prediction.image_quality if prediction and prediction.image_quality
               else {"status": "unknown", "blurScore": None})
    qstatus = quality.get("status", "unknown")
    quality_block = [
        Paragraph(LABELS["quality_section"], s["section_h1"]),
        Paragraph(
            f'{LABELS["quality_status"]}: <b>{qstatus.replace("_", " ").title()}</b>',
            s["body"],
        ),
    ]
    quality_rows = []
    if quality.get("blurScore") is not None:
        quality_rows.append((LABELS["blur_score"], f"{quality['blurScore']}"))
    if quality.get("illuminationScore") is not None:
        quality_rows.append(("Illumination Score", f"{quality['illuminationScore']}"))
    if quality_rows:
        quality_block.append(_kv_table(quality_rows, s, label_w=2.4 * inch))
    quality_block.append(Paragraph(
        "If the image was graded ungradable, please repeat imaging or consult an ophthalmologist.",
        s["body_small"],
    ))
    flow.append(KeepTogether(quality_block))
    flow.append(Spacer(0, 10))

    # ===== AI Classification Result =====
    # A deliberate page break keeps the clinical result, model and review
    # blocks together on a fresh page instead of splitting them.
    flow.append(PageBreak())
    stage = prediction.predicted_class if prediction else 0
    class_label = prediction.class_label if prediction else "N/A"
    confidence = prediction.confidence if prediction and prediction.confidence else 0.0

    classification_block = [
        Paragraph(LABELS["classification_section"], s["section_h1"]),
        Paragraph(
            f'{LABELS["predicted_class"]}: <b>{stage}</b> — {class_label}',
            s["prediction"],
        ),
        Paragraph(
            f'{LABELS["predicted_grade"]}: <b>{stage}</b> &nbsp;|&nbsp; '
            f'{LABELS["predicted_grade_name"]}: <b>{class_label}</b> &nbsp;|&nbsp; '
            f'{LABELS["confidence"]}: <b>{confidence * 100:.1f}%</b>',
            s["body_small"],
        ),
        Paragraph(DR_STAGE_DESCRIPTIONS.get(stage, ""), s["description"]),
    ]
    flow.append(KeepTogether(classification_block))

    # ===== Five-class probability table + visual bars =====
    probs = prediction.probabilities if prediction and prediction.probabilities else [1.0] + [0.0] * 4
    class_names = (prediction.class_names if prediction and prediction.class_names
                   else ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"])

    # Header row
    prob_data = [
        [Paragraph(LABELS["class_name"], s["table_header"]),
         Paragraph(LABELS["probability"], s["table_header"]),
         Paragraph("", s["table_header"])],
    ]
    for i in range(5):
        pct = probs[i] if i < len(probs) else 0.0
        bar = ProbabilityBar(pct, DR_STAGE_COLORS.get(i, NAVY), width=1.72 * inch)
        prob_data.append([
            Paragraph(class_names[i], s["table_cell"]),
            Paragraph(_format_prob(pct), s["table_cell"]),
            bar,
        ])

    prob_table = Table(prob_data, colWidths=[2.2 * inch, 0.95 * inch, 1.85 * inch], hAlign="LEFT")
    prob_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PANEL_BG]),
        ("GRID", (0, 0), (-1, -1), 0.5, RULE),
    ]))
    flow.append(KeepTogether([
        Paragraph(LABELS["probability_section"], s["section_h2"]),
        prob_table,
    ]))
    flow.append(Spacer(0, 10))

    # ===== Model Information =====
    # Every value is coerced to a string: a prediction row with a null
    # device/version must never crash the report.
    model_rows = [
        (LABELS["model_name"],
         (prediction.model_arch or Config.MODEL_ARCH) if prediction else Config.MODEL_ARCH),
        (LABELS["model_version"],
         (prediction.model_version or "dr-lightweight-cnn-v1") if prediction else "dr-lightweight-cnn-v1"),
        (LABELS["model_architecture"],
         (prediction.model_arch or Config.MODEL_ARCH) if prediction else Config.MODEL_ARCH),
        (LABELS["processing_device"],
         (prediction.device or "cpu") if prediction else "cpu"),
        (LABELS["confidence"], f"{prediction.confidence * 100:.1f}%"
         if prediction and prediction.confidence else "N/A"),
    ]
    flow.append(KeepTogether([
        Paragraph(LABELS["model_section"], s["section_h1"]),
        _kv_table(model_rows, s),
    ]))
    flow.append(Spacer(0, 10))

    # ===== Doctor Review =====
    # Stage 4: the review section always states the review status, the
    # authenticated reviewing doctor and the review date. A doctor-confirmed
    # assessment and approved guidance are only printed when they actually
    # exist — nothing is ever inferred or fabricated.
    review_block = [Paragraph(LABELS["review_section"], s["section_h1"])]

    screening_review_status = (getattr(screening, "review_status", None) or "pending").lower()
    if doctor_review:
        raw_status = (doctor_review.status or screening_review_status or "pending").lower()
        status_label = REVIEW_STATUS_LABELS.get(raw_status, LABELS["not_yet_reviewed"])
        status_color = REVIEW_STATUS_COLORS.get(raw_status, colors.Color(0.85, 0.60, 0.10))

        if raw_status == "confirmed":
            assessment_text = (
                "A doctor reviewed this screening and confirmed the AI screening result."
            )
        elif raw_status == "modified":
            assessment_text = (
                "A doctor reviewed this screening and modified the clinical assessment. "
                "The doctor-assigned grade below supersedes the AI screening grade."
            )
        elif raw_status == "rejected":
            assessment_text = (
                "A doctor reviewed this screening and did not confirm the AI screening result. "
                "Clinical assessment is required before any conclusion is drawn."
            )
        elif raw_status == "recapture_required":
            assessment_text = (
                "A doctor reviewed this screening and determined that the image must be "
                "recaptured before a clinical conclusion can be made."
            )
        elif raw_status == "in_progress":
            assessment_text = (
                "A doctor has opened this review and it is still in progress. No clinical "
                "conclusion has been recorded yet."
            )
        else:
            assessment_text = (
                "This screening has been submitted for doctor review and is awaiting "
                "a decision."
            )

        review_block.append(Paragraph(
            f'<b>{LABELS["review_status"]}:</b> '
            f'<font color="{status_color.hexval()}">{status_label}</font>',
            s["body"],
        ))
        review_block.append(Spacer(0, 4))

        doctor_name = (
            doctor_review.doctor.name if getattr(doctor_review, "doctor", None)
            else f"Doctor #{doctor_review.doctor_id}"
        )
        decided_at = (
            getattr(doctor_review, "decided_at", None)
            or getattr(doctor_review, "updated_at", None)
        )
        review_rows = [
            (LABELS["review_doctor"], doctor_name),
            (LABELS["reviewed_at"],
             decided_at.strftime("%B %d, %Y at %I:%M %p") if decided_at else LABELS["not_available"]),
            (LABELS["ai_predicted_grade"],
             (f"{prediction.class_label} "
              f"({prediction.confidence * 100:.1f}% confidence)")
             if prediction else LABELS["not_available"]),
        ]
        if getattr(doctor_review, "doctor_grade_label", None):
            review_rows.append(
                (LABELS["doctor_grade"],
                 f"Grade {doctor_review.doctor_grade} — {doctor_review.doctor_grade_label}")
            )
        review_block.append(_kv_table(review_rows, s))

        review_block.append(Spacer(0, 6))
        review_block.append(Paragraph(
            f'<b>{LABELS["doctor_confirmed"]}:</b> {assessment_text}',
            s["body_small"],
        ))

        if getattr(doctor_review, "clinical_assessment", None):
            review_block.append(Spacer(0, 6))
            review_block.append(Paragraph(f'<b>{LABELS["clinical_assessment"]}:</b>', s["body_small"]))
            for line in str(doctor_review.clinical_assessment).splitlines():
                if line.strip():
                    review_block.append(Paragraph(line.strip(), s["body"]))

        if doctor_review.observations:
            review_block.append(Spacer(0, 6))
            review_block.append(Paragraph(f'<b>{LABELS["clinical_observations"]}:</b>', s["body_small"]))
            for line in str(doctor_review.observations).splitlines():
                if line.strip():
                    review_block.append(Paragraph(line.strip(), s["body"]))

        if getattr(doctor_review, "review_notes", None):
            review_block.append(Spacer(0, 6))
            review_block.append(Paragraph(f'<b>{LABELS["review_notes"]}:</b>', s["body_small"]))
            for line in str(doctor_review.review_notes).splitlines():
                if line.strip():
                    review_block.append(Paragraph(line.strip(), s["body"]))

        if getattr(doctor_review, "recapture_reason", None):
            review_block.append(Spacer(0, 6))
            review_block.append(Paragraph(
                f'<b>Reason for recapture:</b> {doctor_review.recapture_reason}',
                s["body"],
            ))

        if getattr(doctor_review, "referral_initiated", False):
            review_block.append(Spacer(0, 6))
            review_block.append(Paragraph(
                f'<b>{LABELS["doctor_recommendations"]}:</b> A referral has been initiated '
                f'by the reviewing doctor.',
                s["body"],
            ))
    else:
        review_block.append(Paragraph(
            f'<b>{LABELS["review_status"]}:</b> '
            f'<font color="{REVIEW_STATUS_COLORS["pending"].hexval()}">'
            f'{REVIEW_STATUS_LABELS["pending"]}</font>',
            s["body"],
        ))
        review_block.append(Spacer(0, 4))
        review_block.append(Paragraph(
            f'<b>{LABELS["review_pending"]}</b>', s["body"]))
        review_block.append(Spacer(0, 4))
        review_block.append(Paragraph(
            "This screening has not yet been assessed by a doctor. The AI result below "
            "must not be treated as a confirmed finding.",
            s["body_small"],
        ))
    flow.append(KeepTogether(review_block))
    flow.append(Spacer(0, 10))

    # ===== Approved Treatment Guidance (Stage 4) =====
    # Printed only when a doctor explicitly saved and approved it. The AI
    # result never contributes a single word to this block.
    if treatment_guidance is not None:
        guidance_block = [Paragraph(LABELS["treatment_guidance"], s["section_h1"])]
        guidance_rows = [
            (LABELS["guidance_approved_by"],
             (treatment_guidance.approver.name if getattr(treatment_guidance, "approver", None)
              else (treatment_guidance.doctor.name if getattr(treatment_guidance, "doctor", None)
                    else LABELS["not_available"]))),
            (LABELS["guidance_approved_at"],
             treatment_guidance.approved_at.strftime("%B %d, %Y at %I:%M %p")
             if getattr(treatment_guidance, "approved_at", None) else LABELS["not_available"]),
        ]
        if getattr(treatment_guidance, "follow_up_date", None):
            guidance_rows.append(
                (LABELS["follow_up_date"], treatment_guidance.follow_up_date.strftime("%B %d, %Y")))
        guidance_rows.append(
            (LABELS["referral_recommended"],
             LABELS["yes"] if getattr(treatment_guidance, "referral_recommended", False) else LABELS["no"]))
        guidance_block.append(_kv_table(guidance_rows, s))

        guidance_fields = (
            ("clinical_assessment", LABELS["clinical_assessment"]),
            ("recommended_next_steps", LABELS["recommended_next_steps"]),
            ("follow_up_instructions", LABELS["follow_up_instructions"]),
            ("referral_notes", LABELS["referral_notes"]),
            ("treatment_plan", LABELS["treatment_plan"]),
        )
        for attr, label in guidance_fields:
            value = getattr(treatment_guidance, attr, None)
            if not value:
                continue
            guidance_block.append(Spacer(0, 6))
            guidance_block.append(Paragraph(f'<b>{label}:</b>', s["body_small"]))
            for line in str(value).splitlines():
                if line.strip():
                    guidance_block.append(Paragraph(line.strip(), s["body"]))
        flow.append(KeepTogether(guidance_block))
        flow.append(Spacer(0, 10))

    # ===== Patient Guidance Record (Section 10) =====
    # Only what was actually recorded — never an assumed acknowledgement.
    if guidance_record is not None:
        record_block = [Paragraph(LABELS["staff_guidance"], s["section_h1"])]
        record_rows = [
            (LABELS["staff_explained"],
             (guidance_record.staff.name if getattr(guidance_record, "staff", None)
              else LABELS["not_available"])),
            (LABELS["staff_explained_at"],
             guidance_record.updated_at.strftime("%B %d, %Y at %I:%M %p")
             if getattr(guidance_record, "updated_at", None) else LABELS["not_available"]),
            (LABELS["staff_checklist"],
             "Pre-screening: {pre}; Procedure: {proc}; Post-screening: {post}; "
             "Patient acknowledgement recorded: {ack}".format(
                 pre=LABELS["yes"] if guidance_record.pre_screening_explained else LABELS["no"],
                 proc=LABELS["yes"] if guidance_record.procedure_explained else LABELS["no"],
                 post=LABELS["yes"] if guidance_record.post_screening_explained else LABELS["no"],
                 ack=LABELS["yes"] if guidance_record.patient_acknowledged else LABELS["no"],
             )),
        ]
        if getattr(guidance_record, "language_explained", None):
            record_rows.append(("Language Used", guidance_record.language_explained))
        record_block.append(_kv_table(record_rows, s))
        if getattr(guidance_record, "notes", None):
            record_block.append(Spacer(0, 6))
            record_block.append(Paragraph(f'<b>Staff Notes:</b>', s["body_small"]))
            for line in str(guidance_record.notes).splitlines():
                if line.strip():
                    record_block.append(Paragraph(line.strip(), s["body"]))
        flow.append(KeepTogether(record_block))
        flow.append(Spacer(0, 10))

    # ===== Disclaimer =====
    flow.append(KeepTogether([
        Paragraph(LABELS["disclaimer_section"], s["section_h1"]),
        Paragraph(DISCLAIMER_TEXT, s["disclaimer"]),
    ]))

    return flow


# ---------------------------------------------------------------------------
# Report generation entry point
# ---------------------------------------------------------------------------


def generate_report(screening: Screening, doctor_review=None) -> Report:
    """Generate a new unique PDF report and persist the Report row.

    The doctor-review section always reflects the *actual* state of the
    screening: when no review exists the report says "Pending Doctor Review",
    and approved guidance is printed only when a doctor really saved it.
    """
    import functools
    from datetime import datetime, timezone

    prediction = screening.prediction
    patient = screening.patient
    treatment_guidance = getattr(screening, "treatment_guidance", None)
    guidance_record = getattr(screening, "guidance_record", None)

    report_id = generate_id("R")
    out_folder = Path(Config.REPORT_FOLDER)
    out_folder.mkdir(parents=True, exist_ok=True)
    output_path = out_folder / f"{report_id}.pdf"

    st = build_styles()
    flow = build_report_flowables(screening, prediction, patient,
                                  doctor_review=doctor_review, st=st,
                                  treatment_guidance=treatment_guidance,
                                  guidance_record=guidance_record)

    generated_at = datetime.now(timezone.utc)

    # Pass 1: probe build to count total pages for the footer.
    probe = SimpleDocTemplate(
        io.BytesIO(), pagesize=PAGE_SIZE,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=66, bottomMargin=52,
    )
    probe.build(flow)
    total_pages = probe.page

    meta = {
        "reportId": report_id,
        "generatedAt": generated_at.strftime("%Y-%m-%d %H:%M:%S UTC"),
    }

    # Pass 2: real build with header/footer decorations.
    flow = build_report_flowables(screening, prediction, patient,
                                  doctor_review=doctor_review, st=st,
                                  treatment_guidance=treatment_guidance,
                                  guidance_record=guidance_record)
    doc = SimpleDocTemplate(
        str(output_path), pagesize=PAGE_SIZE,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=66, bottomMargin=52,
        title="DR Vision AI — Screening Report",
        author="DR Vision AI",
        subject="Diabetic Retinopathy AI Screening Report",
    )
    decorate = lambda canv, doc_: draw_page_decorations(canv, doc_, meta, total_pages)  # noqa: E731
    doc.build(flow, onFirstPage=decorate, onLaterPages=decorate)

    file_size = output_path.stat().st_size
    report = Report(
        report_id=report_id,
        screening_id=screening.id,
        patient_id=screening.patient_id,
        file_path=str(output_path),
        file_name=output_path.name,
        file_size=file_size,
        version=1,
        generated_at=generated_at,
        # The report reflects the real review state — never a fabricated one.
        reviewed_by=(doctor_review.doctor_id if doctor_review else None),
        reviewed_at=(getattr(doctor_review, "decided_at", None)
                     or getattr(doctor_review, "updated_at", None)
                     if doctor_review else None),
    )
    db.session.add(report)
    db.session.commit()
    return report
