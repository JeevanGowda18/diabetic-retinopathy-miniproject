"""Prediction service: ties the DRModelAdapter AI inference + Grad-CAM together and persists results."""
import logging
import json
from pathlib import Path

import cv2
import numpy as np

from app.db import db
from app.models import Prediction, Screening
from app.utils.security import generate_id

logger = logging.getLogger(__name__)


def run_prediction(screening_id: int) -> Prediction:
    """Run AI inference for an uploaded screening image.

    Uses DRModelAdapter with DRVisionAICNN (IDRiD-trained lightweight CNN)
    as the primary model. Runs genuine Grad-CAM explainability for the
    predicted class, then persists the prediction on the screening.
    """
    screening = Screening.query.get(screening_id)
    if not screening or not screening.image_path:
        raise ValueError("Screening or uploaded image not found.")
    image_path = Path(screening.image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Uploaded image not found at {image_path}")

    try:
        from app.ai.inference import DRModelAdapter

        adapter = DRModelAdapter.get_instance()

        bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError(f"Could not read image: {image_path}")

        # 384x384 CLAHE + ImageNet-normalized inference
        result = adapter.predict_bgr(bgr)

        # ZIP fundus quality assessment (OpenCV metrics on the raw upload)
        from app.ai.quality import assess_fundus_quality

        qa = assess_fundus_quality(bgr)

        prediction = Prediction(
            model_version=result.get("model_version", "dr-lightweight-cnn-v1"),
            model_arch="DRVisionAICNN",
            predicted_class=result["predicted_stage"],
            class_label=result["stage_label"],
            confidence=result["confidence"],
            probabilities_json=json.dumps(result["probabilities"]),
            image_quality_status=qa.usability,
            quality_score=round(float(qa.blur_score), 2),
            preprocessing_json=json.dumps({
                "input_size": 384,
                "resize": "aspect-preserving + black padding",
                "enhancement": "LAB CLAHE (clipLimit=2.0, 8x8 tiles) + Gaussian blur (3x3)",
                "normalization": "ImageNet mean/std",
                "quality": {
                    "usability": qa.usability,
                    "summary": qa.summary_message,
                    "issues": qa.issues,
                    "recommendations": qa.recommendations,
                    "blurScore": round(float(qa.blur_score), 2),
                    "brightnessMean": round(float(qa.brightness_mean), 2),
                    "contrastRms": round(float(qa.contrast_rms), 2),
                    "retinalVisibilityRatio": round(float(qa.retinal_visibility_ratio), 4),
                    "quadrantImbalance": round(float(qa.quadrant_imbalance), 3),
                },
            }),
            inference_time_ms=result["inference_time_ms"],
            device="cpu",
        )

        db.session.add(prediction)
        db.session.commit()

        screening.prediction_id = prediction.id
        screening.status = "predicted"
        db.session.commit()

        # Genuine gradient-based Grad-CAM for the predicted class
        try:
            from app.ai.gradcam import compute_real_gradcam

            model = adapter.model
            if (
                model is not None
                and result.get("tensor") is not None
                and result.get("padded_bgr") is not None
                and result.get("crop_box") is not None
            ):
                cam_output = compute_real_gradcam(
                    model=model,
                    input_tensor=result["tensor"],
                    padded_bgr=result["padded_bgr"],
                    crop_box=result["crop_box"],
                    target_class=result["predicted_stage"],
                )

                from app.config import Config

                out_folder = Path(Config.GRADCAM_FOLDER)
                out_folder.mkdir(parents=True, exist_ok=True)

                base = generate_id("G")
                orig_h, orig_w = bgr.shape[:2]

                # Resize the 384x384 heatmap back to original image dimensions
                heatmap_orig = cv2.resize(
                    cam_output.heatmap_norm, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC
                )
                heatmap_u8 = np.uint8(255 * np.clip(heatmap_orig, 0.0, 1.0))
                heatmap_bgr = cv2.applyColorMap(heatmap_u8, cv2.COLORMAP_JET)

                # Blend over the original image, masked to the retina region
                gray_orig = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
                retina_mask = (gray_orig > 10).astype(np.float32)[..., None]
                blended = (
                    bgr.astype(np.float32) * (1.0 - 0.45 * retina_mask)
                    + heatmap_bgr.astype(np.float32) * (0.45 * retina_mask)
                )
                overlay_bgr = np.clip(blended, 0, 255).astype(np.uint8)

                heatmap_path = out_folder / f"{base}_heatmap.png"
                overlay_path = out_folder / f"{base}_overlay.png"
                cv2.imwrite(str(heatmap_path), heatmap_bgr)
                cv2.imwrite(str(overlay_path), overlay_bgr)

                # Convention: gradcam_path points at the overlay; the pure
                # heatmap sits next to it with the matching _heatmap suffix.
                screening.gradcam_path = str(overlay_path)
                db.session.commit()

                # Stash the explanation text for the frontend/report
                try:
                    _pre = json.loads(prediction.preprocessing_json or "{}")
                except Exception:  # noqa: BLE001
                    _pre = {}
                _pre["gradcam_explanation"] = cam_output.explanation
                prediction.preprocessing_json = json.dumps(_pre)
                db.session.commit()
            else:
                prediction.gradcam_error = "Grad-CAM could not be computed - model or image data unavailable"
                db.session.commit()

        except Exception as gradcam_error:  # noqa: BLE001
            # Never fail the screening because explainability failed
            logger.warning("Grad-CAM failed for screening %s: %s", screening_id, gradcam_error)
            prediction.gradcam_error = str(gradcam_error)
            db.session.commit()

        db.session.refresh(prediction)
        return prediction

    except RuntimeError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error("Prediction failed for screening %s: %s", screening_id, exc)
        raise RuntimeError(f"AI inference failed: {exc}") from exc
