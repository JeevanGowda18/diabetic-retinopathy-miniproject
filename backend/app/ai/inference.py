"""Real model inference for DR Vision AI.

Handles:
  - Loading the trained checkpoint (PyTorch)
  - Consistent preprocessing
  - Prediction of all 5 class probabilities
  - Image quality assessment
  - Error detection for invalid/low-quality images
"""
import json
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import torch

from app.ai.model import build_model
from app.ai.preprocessing import full_preprocess
from app.config import Config

DR_CLASSES = [
    {"id": 0, "label": "No DR", "abbrev": "No DR"},
    {"id": 1, "label": "Mild NPDR", "abbrev": "Mild NPDR"},
    {"id": 2, "label": "Moderate NPDR", "abbrev": "Moderate NPDR"},
    {"id": 3, "label": "Severe NPDR", "abbrev": "Severe NPDR"},
    {"id": 4, "label": "Proliferative DR", "abbrev": "Proliferative DR"},
]


class ModelLoader:
    """Caches and loads the trained DR Vision AI model."""

    _cached = None

    @classmethod
    def load(cls, model_path: Optional[Path] = None, device: Optional[str] = None):
        if cls._cached is not None:
            return cls._cached
        device = device or Config.DEFAULT_DEVICE or "cpu"
        if device not in ("cpu",) and not torch.cuda.is_available():
            device = "cpu"
        model_path = Path(model_path or Config.MODEL_PATH)
        if not model_path.exists():
            raise RuntimeError(
                f"Model checkpoint not found at {model_path}. "
                "Run scripts/train_model.py to train and save the model first."
            )
        model = build_model(num_classes=Config.NUM_CLASSES, device=device)
        state = torch.load(model_path, map_location=device, weights_only=True)
        # Support both a raw state_dict and a full checkpoint dict
        if isinstance(state, dict) and "state_dict" in state:
            state = state["state_dict"]
        model.load_state_dict(state)
        model.eval()
        cls._cached = (model, device)
        return cls._cached

    @classmethod
    def reset_cache(cls):
        cls._cached = None


def assess_image_quality(tensor: torch.Tensor, original: np.ndarray) -> Dict:
    """
    Assess fundus image quality.

    Fundus photographs are inherently smooth, so thresholds are calibrated on
    retina images at the model input scale (384 px), not on natural photos.

    Metrics:
      - blur: variance of the Laplacian (higher = sharper)
      - illumination: standard deviation of grayscale
      - brightness: mean of the brightest channel (proxy for exposure)
    """
    from app.ai.preprocessing import resize_with_aspect

    # Measure at the model's input scale so the numbers mean the same thing
    # for every camera resolution.
    small, _ = resize_with_aspect(original, size=Config.MODEL_INPUT_SIZE)
    gray = small.mean(axis=2)
    blur_score = float(cv2_laplacian_var(gray))
    illum_score = float(gray.std())
    brightness_score = float(small.max(axis=2).mean())

    if blur_score > 30 and illum_score > 15 and brightness_score > 25:
        status = "good"
    elif blur_score > 7 and illum_score > 6 and brightness_score > 10:
        status = "needs_review"
    else:
        status = "ungradable"

    return {
        "status": status,
        "blurScore": round(blur_score, 2),
        "illuminationScore": round(illum_score, 2),
        "brightnessScore": round(brightness_score, 2),
    }


def cv2_laplacian_var(gray: np.ndarray) -> float:
    import cv2
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def predict(image_path: str) -> Dict:
    """
    Run real inference on an image file.

    Returns:
      {
        "predictedClass": int, "classLabel": str, "confidence": float,
        "probabilities": [p0..p4], "modelVersion": str, "imageQuality": {...},
        "preprocessing": {...}, "device": str, "inferenceTimeMs": float
      }
    Raises RuntimeError when the model is missing or inference fails.
    """
    from app.ai.preprocessing import load_image_bgr, bgr_to_rgb

    model, device = ModelLoader.load()
    start = time.time()

    tensor, meta = full_preprocess(image_path, size=Config.MODEL_INPUT_SIZE)
    with torch.no_grad():
        logits = model(tensor.unsqueeze(0))
    probs = torch.softmax(logits, dim=1)[0].cpu().numpy().astype(np.float32)

    predicted_idx = int(np.argmax(probs))
    confidence = float(probs[predicted_idx])

    original_rgb = bgr_to_rgb(load_image_bgr(image_path))
    quality = assess_image_quality(tensor, original_rgb)

    return {
        "predictedClass": predicted_idx,
        "classLabel": DR_CLASSES[predicted_idx]["label"],
        "confidence": round(confidence, 6),
        "probabilities": [float(p) for p in probs],
        "modelVersion": Config.MODEL_ARCH,
        "modelArch": Config.MODEL_ARCH,
        "device": device,
        "imageQuality": quality,
        "preprocessing": meta,
        "inferenceTimeMs": round((time.time() - start) * 1000, 1),
        "numClasses": Config.NUM_CLASSES,
        "classNames": [c["label"] for c in DR_CLASSES],
    }


def predict_from_tensor(tensor: torch.Tensor) -> Dict:
    model, device = ModelLoader.load()
    with torch.no_grad():
        logits = model(tensor.unsqueeze(0))
    probs = torch.softmax(logits, dim=1)[0].cpu().numpy().astype(np.float32)
    predicted_idx = int(np.argmax(probs))
    return {
        "predictedClass": predicted_idx,
        "classLabel": DR_CLASSES[predicted_idx]["label"],
        "confidence": float(probs[predicted_idx]),
        "probabilities": [float(p) for p in probs],
        "modelVersion": Config.MODEL_ARCH,
        "device": device,
    }


def validate_image_file(path: str) -> Dict:
    """
    Basic image validation before screening.
    Returns {"valid": bool, "error": str|None, "metadata": {...}}
    """
    from app.ai.preprocessing import load_image_bgr

    try:
        img = load_image_bgr(path)
    except Exception as exc:  # noqa: BLE001
        return {"valid": False, "error": f"Could not decode image: {exc}", "metadata": {}}
    h, w = img.shape[:2]
    if h < 100 or w < 100:
        return {"valid": False, "error": f"Image too small ({w}x{h}). Minimum 100x100 required.", "metadata": {"width": w, "height": h}}
    if min(h, w) > 15000:
        return {"valid": False, "error": "Image too large. Please upload a smaller image.", "metadata": {"width": w, "height": h}}
    return {"valid": True, "error": None, "metadata": {"width": w, "height": h}}
