"""PyTorch Model Adapter & Real 5-Class DR Inference Engine."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

DR_STAGE_LABELS = {
    0: "No DR",
    1: "Mild NPDR",
    2: "Moderate NPDR",
    3: "Severe NPDR",
    4: "Proliferative DR",
}


class ConvBlock(nn.Module):
    """Double Conv3x3+BN+ReLU block matching the trained IDRiD checkpoint."""

    def __init__(self, in_ch: int, out_ch: int, stride: int = 2):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, kernel_size=3, stride=stride, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, kernel_size=3, stride=1, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(x)


class DRVisionAICNN(nn.Module):
    """5-class Diabetic Retinopathy CNN architecture (~2.5M params, 384x384 RGB input)."""

    def __init__(self, num_classes: int = 5):
        super().__init__()
        self.features = nn.Sequential(
            ConvBlock(3, 32, stride=2),
            nn.MaxPool2d(2),
            ConvBlock(32, 48, stride=2),
            nn.MaxPool2d(2),
            ConvBlock(48, 64, stride=2),
            nn.MaxPool2d(2),
            ConvBlock(64, 80, stride=2),
            nn.AdaptiveAvgPool2d((2, 2)),
        )
        self.classifier = nn.Sequential(
            nn.Dropout(p=0.4),
            nn.Linear(80 * 4, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)

    def gradcam_target_layer(self) -> nn.Module:
        """Final Conv2d(80, 80) before AdaptiveAvgPool2d."""
        return self.features[6].conv[3]


def preprocess_for_drvision_cnn(image_bgr: np.ndarray, size: int = 384) -> tuple[torch.Tensor, np.ndarray, tuple[int, int, int, int]]:
    """
    Exact preprocessing matching IDRiD training pipeline:
    1. Aspect-preserving resize to fit `size x size` + black pad to square
    2. LAB luminance CLAHE (clipLimit=2.0, tileGridSize=(8,8))
    3. Mild 3x3 Gaussian denoise
    4. BGR->RGB, [0,1] scale, ImageNet mean/std normalization
    Returns: (1x3x384x384 tensor, 384x384 padded BGR image for Grad-CAM alignment, (x0, y0, nw, nh))
    """
    h, w = image_bgr.shape[:2]
    scale = min(size / float(w), size / float(h))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))

    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    resized = cv2.resize(image_bgr, (nw, nh), interpolation=interp)

    canvas = np.zeros((size, size, 3), dtype=np.uint8)
    y0 = (size - nh) // 2
    x0 = (size - nw) // 2
    canvas[y0 : y0 + nh, x0 : x0 + nw] = resized

    lab = cv2.cvtColor(canvas, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_chan = clahe.apply(l_chan)
    enhanced = cv2.cvtColor(cv2.merge([l_chan, a_chan, b_chan]), cv2.COLOR_LAB2BGR)
    enhanced = cv2.GaussianBlur(enhanced, (3, 3), 0)

    rgb = cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    norm = (rgb - mean) / std
    tensor = torch.from_numpy(norm.transpose(2, 0, 1)).unsqueeze(0).contiguous()
    return tensor, canvas, (x0, y0, nw, nh)


class DRModelAdapter:
    """Singleton model adapter verifying checkpoint compatibility before running inference."""

    _instance: "DRModelAdapter | None" = None
    _lock = threading.Lock()

    def __init__(self, weights_path: Path | None = None, metrics_path: Path | None = None, device_name: str = "cpu"):
        from app.config import Config

        self.weights_path = Path(weights_path or Config.MODEL_WEIGHTS_PATH)
        self.metrics_path = Path(metrics_path or Config.MODEL_METRICS_PATH)
        self.device = torch.device("cuda" if device_name == "cuda" and torch.cuda.is_available() else "cpu")

        self.model: DRVisionAICNN | None = None
        self.available = False
        self.status = "unavailable"
        self.message = "AI model unavailable — screening prediction cannot be generated."
        self.model_name: str | None = None
        self.model_version: str | None = None
        self.architecture: str | None = None
        self.input_size: int | None = None
        self.evaluation_summary: dict[str, Any] | None = None
        self.clinical_validation_status = "Clinical model performance has not been established."

        self._load_checkpoint()

    @classmethod
    def get_instance(cls, weights_path: Path | None = None, metrics_path: Path | None = None, device_name: str = "cpu") -> "DRModelAdapter":
        with cls._lock:
            if cls._instance is None or (weights_path and Path(weights_path) != cls._instance.weights_path):
                cls._instance = cls(weights_path=weights_path, metrics_path=metrics_path, device_name=device_name)
            return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        with cls._lock:
            cls._instance = None

    def _load_checkpoint(self) -> None:
        if not self.weights_path.exists() or not self.weights_path.is_file():
            self.available = False
            self.status = "weights_missing"
            self.message = "AI model unavailable — screening prediction cannot be generated."
            return

        try:
            state_dict = torch.load(str(self.weights_path), map_location=self.device, weights_only=True)
            if isinstance(state_dict, dict) and "state_dict" in state_dict:
                state_dict = state_dict["state_dict"]

            # Verify architecture compatibility against DRVisionAICNN
            expected_keys = set(DRVisionAICNN(num_classes=5).state_dict().keys())
            if set(state_dict.keys()) != expected_keys:
                self.available = False
                self.status = "incompatible_checkpoint"
                self.message = (
                    "AI model unavailable — screening prediction cannot be generated "
                    "(checkpoint keys do not match verified DRVisionAICNN architecture)."
                )
                return

            model = DRVisionAICNN(num_classes=5)
            model.load_state_dict(state_dict, strict=True)
            model.to(self.device)
            model.eval()

            self.model = model
            self.available = True
            self.status = "ready"
            self.model_name = "DRVisionAICNN (IDRiD-Trained)"
            self.model_version = "dr-lightweight-cnn-v1"
            self.architecture = "4-Block Strided CNN + AdaptiveAvgPool(2x2) + 5-Class Head"
            self.input_size = 384
            self.message = f"Loaded verified checkpoint ({self.weights_path.name}) on {self.device}."

            if self.metrics_path.exists():
                try:
                    report = json.loads(self.metrics_path.read_text(encoding="utf-8"))
                    overall = report.get("overall", {})
                    ds = report.get("dataset", {})
                    self.evaluation_summary = {
                        "dataset_name": ds.get("name", "IDRiD"),
                        "test_size": int(ds.get("testSize", 0)),
                        "accuracy": round(float(overall.get("accuracy", 0.0)), 4),
                        "f1_macro": round(float(overall.get("f1Macro", 0.0)), 4),
                        "roc_auc_macro": round(float(overall.get("rocAucMacro", 0.0)), 4),
                    }
                    self.clinical_validation_status = (
                        f"Research model evaluated on {self.evaluation_summary['test_size']} unseen "
                        f"{self.evaluation_summary['dataset_name']} images "
                        f"(Accuracy: {self.evaluation_summary['accuracy']*100:.1f}%, "
                        f"Macro-F1: {self.evaluation_summary['f1_macro']:.3f}, "
                        f"Macro ROC-AUC: {self.evaluation_summary['roc_auc_macro']:.3f}). "
                        "Not clinically validated for autonomous diagnosis."
                    )
                except Exception:
                    pass
        except Exception as exc:
            self.model = None
            self.available = False
            self.status = "load_error"
            self.message = f"AI model unavailable — screening prediction cannot be generated ({exc})."

    def get_status(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "status": self.status,
            "message": self.message,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "architecture": self.architecture,
            "input_size": self.input_size,
            "class_mapping": {str(k): v for k, v in DR_STAGE_LABELS.items()},
            "gradcam_supported": self.available,
            "clinical_validation_status": self.clinical_validation_status,
            "evaluation_summary": self.evaluation_summary,
        }

    def predict_bgr(
        self,
        image_bgr: np.ndarray,
        confidence_threshold: float = 0.70,
        margin_threshold: float = 0.15,
    ) -> dict[str, Any]:
        if not self.available or self.model is None:
            raise RuntimeError("AI model unavailable — screening prediction cannot be generated.")

        t0 = time.perf_counter()
        tensor, padded_bgr, crop_box = preprocess_for_drvision_cnn(image_bgr, size=384)
        tensor = tensor.to(self.device)
        self.model.eval()

        with torch.no_grad():
            logits = self.model(tensor)
            probs = F.softmax(logits, dim=1).cpu().numpy()[0]

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        probs_list = [round(float(p), 6) for p in probs]
        predicted_stage = int(np.argmax(probs))
        confidence = float(probs[predicted_stage])

        sorted_probs = np.sort(probs)[::-1]
        top2_margin = float(sorted_probs[0] - sorted_probs[1]) if len(sorted_probs) >= 2 else confidence

        uncertainty_reasons: list[str] = []
        if confidence < confidence_threshold:
            uncertainty_reasons.append(
                f"Maximum class probability ({confidence * 100:.1f}%) is below provisional {confidence_threshold * 100:.0f}% threshold."
            )
        if top2_margin < margin_threshold:
            uncertainty_reasons.append(
                f"Top-2 probability margin ({top2_margin * 100:.1f} pp) is below provisional {margin_threshold * 100:.0f} pp threshold."
            )

        return {
            "model_name": self.model_name,
            "model_version": self.model_version,
            "predicted_stage": predicted_stage,
            "stage_label": DR_STAGE_LABELS[predicted_stage],
            "confidence": confidence,
            "probabilities": probs_list,
            "top2_margin": top2_margin,
            "uncertainty_warning": len(uncertainty_reasons) > 0,
            "uncertainty_reasons": uncertainty_reasons,
            "threshold_note": (
                f"Provisional engineering thresholds (<{confidence_threshold*100:.0f}% confidence or "
                f"<{margin_threshold*100:.0f} pp top-2 margin), not clinically validated thresholds. "
                "Never downgrade clinical urgency because confidence is low."
            ),
            "inference_time_ms": elapsed_ms,
            "tensor": tensor,
            "padded_bgr": padded_bgr,
            "crop_box": crop_box,
        }
