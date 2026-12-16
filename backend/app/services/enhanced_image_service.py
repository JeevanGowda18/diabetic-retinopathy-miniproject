"""Display-only enhanced retinal preview.

This service produces a *visual aid* for the doctor review workspace: the
CLAHE + denoise view of the stored fundus image, using exactly the same
preprocessing helpers the inference pipeline uses.

It deliberately does NOT:
  * run the model, alter any probability or classification,
  * touch Grad-CAM generation,
  * touch the image-quality assessment.

The enhanced image is never used for grading — it exists so a clinician can
see the contrast/illumination-normalised version of the retina alongside the
original photograph. Failures are reported honestly; nothing is fabricated.
"""
from pathlib import Path

from app.ai.preprocessing import (
    bgr_to_rgb, clahe_equalize, denoise, load_image_bgr, pad_to_square, resize_with_aspect,
)
from app.config import Config


def enhanced_image_path(screening_id: int) -> Path:
    """Deterministic on-disk location for a screening's enhanced preview."""
    return Path(Config.ENHANCED_FOLDER) / f"enhanced_s{screening_id}.png"


def ensure_enhanced_image(screening) -> tuple[str | None, str | None]:
    """Generate (or reuse) the enhanced preview for a screening.

    Returns ``(path, error)``. Exactly one of the two is ever set: on success
    ``path`` points at the written PNG and ``error`` is None; on failure
    ``path`` is None and ``error`` explains what went wrong.
    """
    if screening is None:
        return None, "Screening not found."

    source = screening.image_path
    if not source or not Path(source).exists():
        return None, "Original fundus image is not available on disk."

    target = enhanced_image_path(screening.id)
    try:
        if target.exists() and target.stat().st_mtime >= Path(source).stat().st_mtime:
            return str(target), None

        import cv2

        img = load_image_bgr(str(source))
        rgb = bgr_to_rgb(img)
        resized, _scale = resize_with_aspect(rgb, size=Config.MODEL_INPUT_SIZE)
        square = pad_to_square(resized, size=Config.MODEL_INPUT_SIZE, value=0)
        square = clahe_equalize(square)
        square = denoise(square, strength=3)

        target.parent.mkdir(parents=True, exist_ok=True)
        # cv2 expects BGR; convert back so the colours on disk match what the
        # model actually consumed.
        bgr = cv2.cvtColor(square, cv2.COLOR_RGB2BGR)
        if not cv2.imwrite(str(target), bgr):
            return None, "Could not write the enhanced preview image."
        return str(target), None
    except Exception as exc:  # noqa: BLE001
        # Honest failure — the caller reports it instead of hiding it.
        return None, f"Could not build the enhanced preview: {exc}"
