"""Prediction service: ties the AI inference + Grad-CAM together and persists results."""
from pathlib import Path
from typing import Optional

from app.ai import gradcam, inference
from app.db import db
from app.models import Prediction, Screening
from app.utils.security import generate_id


def run_prediction(screening_id: int) -> Prediction:
    """
    Run real AI inference + Grad-CAM for an uploaded screening image.
    Persists the prediction and associates it with the screening.
    """
    screening = Screening.query.get(screening_id)
    if not screening or not screening.image_path:
        raise ValueError("Screening or uploaded image not found.")
    image_path = Path(screening.image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Uploaded image not found at {image_path}")

    result = inference.predict(str(image_path))

    # Validate that we actually ran the model (never hardcoded values)
    if "predictedClass" not in result or "probabilities" not in result:
        raise RuntimeError("Model inference did not return expected fields.")

    prediction = Prediction(
        model_version=result["modelVersion"],
        model_arch=result["modelArch"],
        predicted_class=result["predictedClass"],
        class_label=result["classLabel"],
        confidence=result["confidence"],
        probabilities_json=__import__("json").dumps(result["probabilities"]),
        image_quality_status=result["imageQuality"]["status"],
        quality_score=result["imageQuality"].get("blurScore"),
        preprocessing_json=__import__("json").dumps(result["preprocessing"]),
        inference_time_ms=result["inferenceTimeMs"],
        device=result["device"],
    )
    db.session.add(prediction)
    db.session.commit()

    screening.prediction_id = prediction.id
    screening.status = "predicted"
    db.session.commit()

    # Generate genuine Grad-CAM
    try:
        gcam = gradcam.generate_gradcam(str(image_path), result["predictedClass"])
        screening.gradcam_path = gcam["gradcamPath"]
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        # Honest failure: report it; do not fabricate an image
        prediction.gradcam_error = getattr(prediction, "gradcam_error", None) or str(exc)
        db.session.commit()

    db.session.refresh(prediction)
    return prediction
