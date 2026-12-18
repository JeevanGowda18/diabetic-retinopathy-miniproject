"""OpenCV Fundus Image Quality Assessment Module."""
from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass
class QualityAssessment:
    blur_score: float
    brightness_mean: float
    contrast_rms: float
    resolution_width: int
    resolution_height: int
    retinal_visibility_ratio: float
    quadrant_imbalance: float
    usability: str  # "good" | "acceptable" | "ungradable"
    summary_message: str
    issues: list[str]
    recommendations: list[str]


def assess_fundus_quality(image_bgr: np.ndarray) -> QualityAssessment:
    """
    Evaluate fundus photograph usability using OpenCV:
    - Blur (masked Laplacian variance)
    - Brightness (mean luminance in retinal field)
    - Contrast (RMS std dev in retinal field)
    - Resolution (width x height)
    - Retinal visibility (retinal mask FOV ratio + quadrant uniformity)
    """
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)

    # 1. Retinal mask & visibility ratio
    _, binary = cv2.threshold(gray, 16, 255, cv2.THRESH_BINARY)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    mask = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    retinal_pixels = int(cv2.countNonZero(mask))
    total_pixels = max(1, h * w)
    fov_ratio = retinal_pixels / float(total_pixels)

    # Evaluate inside retinal region when enough foreground exists
    if retinal_pixels >= 100:
        region_vals = gray[mask > 0]
    else:
        region_vals = gray.reshape(-1)

    brightness_mean = float(np.mean(region_vals))
    contrast_rms = float(np.std(region_vals))

    # 2. Blur via Laplacian variance inside retinal mask (normalized at max 512px edge for scale invariance)
    scale = min(1.0, 512.0 / float(max(h, w)))
    if scale < 1.0:
        resized_gray = cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
        resized_mask = cv2.resize(mask, (resized_gray.shape[1], resized_gray.shape[0]), interpolation=cv2.INTER_NEAREST)
    else:
        resized_gray = gray
        resized_mask = mask

    lap = cv2.Laplacian(resized_gray, cv2.CV_64F)
    if cv2.countNonZero(resized_mask) >= 100:
        lap_vals = lap[resized_mask > 0]
        blur_score = float(lap_vals.var()) if len(lap_vals) > 0 else 0.0
    else:
        blur_score = float(lap.var())

    # 3. Quadrant illumination uniformity
    mh, mw = h // 2, w // 2
    quad_means = []
    for q_slice in [
        gray[:mh, :mw],
        gray[:mh, mw:],
        gray[mh:, :mw],
        gray[mh:, mw:],
    ]:
        nz = q_slice[q_slice > 16]
        quad_means.append(float(np.mean(nz)) if len(nz) > 20 else 0.0)
    pos_quads = [m for m in quad_means if m > 0]
    if len(pos_quads) >= 2 and min(pos_quads) > 1e-3:
        quadrant_imbalance = float(max(pos_quads) / min(pos_quads))
    else:
        quadrant_imbalance = 9.9

    issues: list[str] = []
    recommendations: list[str] = []
    ungradable_reasons = 0
    borderline_reasons = 0

    # Resolution evaluation
    if min(w, h) < 224:
        ungradable_reasons += 1
        issues.append(f"Resolution too low ({w}x{h}px; minimum 224x224px required).")
        recommendations.append("Capture at camera native resolution (>= 512px) without heavy cropping.")
    elif min(w, h) < 384:
        borderline_reasons += 1
        issues.append(f"Moderate resolution ({w}x{h}px; >= 384px preferred).")
        recommendations.append("Use full fundus camera resolution when available.")

    # Retinal visibility evaluation
    if fov_ratio < 0.15:
        ungradable_reasons += 1
        issues.append(f"Retinal field visibility too low ({fov_ratio * 100:.1f}% of frame).")
        recommendations.append("Center the pupil and move the fundus lens closer before capturing.")
    elif fov_ratio < 0.25:
        borderline_reasons += 1
        issues.append(f"Partial retinal framing ({fov_ratio * 100:.1f}% visible).")
        recommendations.append("Align the optic disc and macula centrally within the frame.")

    # Blur evaluation (retinal captures are smoother than natural photos; tuned thresholds)
    if blur_score < 8.0:
        ungradable_reasons += 1
        issues.append(f"Severe blur or lack of vascular focus (Laplacian variance {blur_score:.1f}).")
        recommendations.append("Refocus the camera on retinal vessels and ask the patient to fixate steadily.")
    elif blur_score < 22.0:
        borderline_reasons += 1
        issues.append(f"Mild softness / blur detected (Laplacian variance {blur_score:.1f}).")
        recommendations.append("Stabilize the handheld/tabletop camera to sharpen vessel detail.")

    # Brightness evaluation
    if brightness_mean < 18.0:
        ungradable_reasons += 1
        issues.append(f"Severely underexposed image (mean luminance {brightness_mean:.1f}/255).")
        recommendations.append("Increase camera illumination, dim room lights, or verify pupil dilation.")
    elif brightness_mean > 240.0:
        ungradable_reasons += 1
        issues.append(f"Severely overexposed / flash washed out (mean luminance {brightness_mean:.1f}/255).")
        recommendations.append("Reduce flash intensity or reposition to avoid corneal reflection.")
    elif brightness_mean < 35.0 or brightness_mean > 215.0:
        borderline_reasons += 1
        issues.append(f"Suboptimal exposure (mean luminance {brightness_mean:.1f}/255).")
        recommendations.append("Adjust illumination slightly for balanced retinal vessel contrast.")

    # Contrast evaluation
    if contrast_rms < 10.0:
        ungradable_reasons += 1
        issues.append(f"Insufficient retinal contrast (RMS contrast {contrast_rms:.1f}).")
        recommendations.append("Check for lens haze, media opacity (cataract), or camera focus.")
    elif contrast_rms < 18.0:
        borderline_reasons += 1
        issues.append(f"Low retinal contrast (RMS contrast {contrast_rms:.1f}).")
        recommendations.append("Ensure clean lens optics and even illumination.")

    # Quadrant illumination imbalance
    if quadrant_imbalance > 4.5:
        borderline_reasons += 1
        issues.append(f"Uneven illumination across retinal quadrants (ratio {quadrant_imbalance:.1f}x).")
        recommendations.append("Re-center camera axis to avoid peripheral shadowing.")

    if ungradable_reasons > 0:
        usability = "ungradable"
        summary = (
            "Poor quality / Ungradable: Image fails clinical visibility checks. "
            "AI classification is blocked — recapture fundus photograph or refer for clinician assessment."
        )
    elif borderline_reasons > 0:
        usability = "acceptable"
        summary = (
            "Acceptable quality: Minor lighting, framing, or sharpness caveats detected. "
            "Suitable for AI decision-support with careful clinician review."
        )
    else:
        usability = "good"
        summary = "Good quality: Retinal vessels, exposure, contrast, and field coverage are well-suited for screening."

    return QualityAssessment(
        blur_score=blur_score,
        brightness_mean=brightness_mean,
        contrast_rms=contrast_rms,
        resolution_width=w,
        resolution_height=h,
        retinal_visibility_ratio=fov_ratio,
        quadrant_imbalance=quadrant_imbalance,
        usability=usability,
        summary_message=summary,
        issues=issues,
        recommendations=recommendations,
    )
