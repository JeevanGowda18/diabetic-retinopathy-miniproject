"""Model evaluation data service for DR Vision AI.

Loads a verified evaluation report produced by
``app.scripts.evaluate_model`` (which runs the existing inference pipeline
over the dataset's held-out labelled test set) and shapes it for the admin
dashboard.

If a full evaluation report is not present, the service falls back to the
training-time ``metrics.json`` (accuracy, macro averages, confusion matrix
and per-class metrics). Anything that is genuinely missing is reported as
unavailable rather than estimated.

This service never fabricates a metric value.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import Config

CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]
NUM_CLASSES = Config.NUM_CLASSES

GENERATE_INSTRUCTIONS = [
    "Run the evaluation script from the backend folder:",
    "python -m app.scripts.evaluate_model",
    "It loads the trained checkpoint, runs the existing inference pipeline over "
    "the dataset's held-out labelled test set and writes "
    "data/model/evaluation_report.json.",
    "The report is then served automatically by /api/admin/model-evaluation.",
]

FALLBACK_INSTRUCTIONS = [
    "A full evaluation report was not found. Only the training-time metrics file "
    "is available, so ROC curves, Precision-Recall curves and per-sample "
    "confidence data are unavailable.",
    "Generate the full report from the backend folder:",
    "python -m app.scripts.evaluate_model",
]


def _model_dir() -> Path:
    return Path(Config.DATA_DIR) / "model"


def _read_json(path: Path) -> Optional[dict]:
    try:
        if not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _specificity_from_cm(cm: list[list[int]]) -> list[float]:
    """Derive one-vs-rest specificity per class from the confusion matrix."""
    total = sum(sum(row) for row in cm)
    out = []
    for c in range(len(cm)):
        tp = cm[c][c]
        fn = sum(cm[c]) - tp
        fp = sum(row[c] for row in cm) - tp
        tn = total - tp - fn - fp
        denom = tn + fp
        out.append(float(tn / denom) if denom > 0 else 0.0)
    return out


def _one_vs_rest_accuracy_from_cm(cm: list[list[int]]) -> list[float]:
    """One-vs-rest accuracy per class: (TP + TN) / total, from the confusion matrix."""
    total = sum(sum(row) for row in cm)
    out = []
    for c in range(len(cm)):
        tp = cm[c][c]
        fn = sum(cm[c]) - tp
        fp = sum(row[c] for row in cm) - tp
        tn = total - tp - fn - fp
        out.append(float((tp + tn) / total) if total > 0 else 0.0)
    return out


def _file_mtime_iso(path: Path) -> Optional[str]:
    try:
        ts = path.stat().st_mtime
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    except OSError:
        return None


def _normalise_from_training_metrics(metrics_doc: dict) -> Optional[dict]:
    """Build a partial payload from the training-time metrics.json."""
    m = metrics_doc.get("metrics") or {}
    if not m:
        return None

    cm = m.get("confusionMatrix")
    report = m.get("classificationReport") or {}
    per_class_src = m.get("perClass") or {}

    specificity = _specificity_from_cm(cm) if cm else [None] * NUM_CLASSES
    ovr_accuracy = _one_vs_rest_accuracy_from_cm(cm) if cm else [None] * NUM_CLASSES

    per_class = []
    for c in range(NUM_CLASSES):
        src = per_class_src.get(str(c)) or report.get(str(c)) or {}
        per_class.append({
            "classId": c,
            "className": CLASS_NAMES[c],
            "precision": _opt_float(src.get("precision")),
            "recall": _opt_float(src.get("recall")),
            "sensitivity": _opt_float(src.get("recall")),
            "specificity": _opt_float(specificity[c]) if cm else None,
            "oneVsRestAccuracy": _opt_float(ovr_accuracy[c]) if cm else None,
            "f1": _opt_float(src.get("f1") if "f1" in src else src.get("f1-score")),
            "support": int(src.get("support", 0) or 0),
        })

    total = sum(row[c] for c, row in enumerate(cm)) if cm else 0
    correct = sum(cm[c][c] for c in range(len(cm))) if cm else 0

    macro_spec = None
    if cm and all(s is not None for s in specificity):
        macro_spec = sum(specificity) / len(specificity)

    class_distribution = []
    for c in range(NUM_CLASSES):
        support = per_class[c]["support"]
        class_distribution.append({
            "classId": c,
            "className": CLASS_NAMES[c],
            "support": support,
            "supportPercent": (support / total * 100) if total else 0.0,
        })

    return {
        "available": True,
        "source": "training-metrics",
        "generatedAt": _file_mtime_iso(_model_dir() / "metrics.json"),
        "modelName": Config.MODEL_ARCH,
        "modelVersion": m.get("rocAuc") is not None and Config.MODEL_ARCH or Config.MODEL_ARCH,
        "device": Config.DEFAULT_DEVICE or "cpu",
        "inputSize": Config.MODEL_INPUT_SIZE,
        "dataset": {
            "name": "IDRiD — B. Disease Grading",
            "path": metrics_doc.get("dataset"),
            "testSize": metrics_doc.get("testSize"),
            "trainPoolSize": metrics_doc.get("trainSize"),
            "numClasses": NUM_CLASSES,
            "classNames": CLASS_NAMES,
        },
        "overall": {
            "accuracy": _opt_float(m.get("accuracy")),
            "balancedAccuracy": None,
            "precisionMacro": _opt_float(m.get("precision_macro")),
            "recallMacro": _opt_float(m.get("recall_macro")),
            "sensitivityMacro": _opt_float(m.get("recall_macro")),
            "specificityMacro": _opt_float(macro_spec),
            "f1Macro": _opt_float(m.get("f1_macro")),
            "f1Weighted": _opt_float((report.get("weighted avg") or {}).get("f1-score")),
            "rocAucMacro": _opt_float(m.get("rocAuc")),
            "correctPredictions": correct or None,
            "incorrectPredictions": (total - correct) if cm else None,
            "totalPredictions": total or None,
        },
        "perClass": per_class,
        "confusionMatrix": cm,
        "classDistribution": class_distribution,
        "rocCurve": None,
        "prCurve": None,
        "samples": None,
        "availability": {
            "rocCurve": False,
            "prCurve": False,
            "samples": False,
            "confusionMatrix": bool(cm),
            "classDistribution": bool(cm),
            "perClass": True,
        },
        "instructions": FALLBACK_INSTRUCTIONS,
    }


def _opt_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_evaluation() -> dict:
    """Return the evaluation payload for the admin dashboard."""
    model_dir = _model_dir()
    full_path = model_dir / "evaluation_report.json"
    metrics_path = model_dir / "metrics.json"

    full = _read_json(full_path)
    if full and full.get("overall") is not None:
        overall = dict(full.get("overall") or {})
        per_class = list(full.get("perClass") or [])
        cm = full.get("confusionMatrix")

        # Enrich per-class entries with one-vs-rest accuracy derived from the
        # confusion matrix, so class scope uses the same traceable source.
        if cm:
            ovr_acc = _one_vs_rest_accuracy_from_cm(cm)
            for idx, entry in enumerate(per_class):
                if idx < len(ovr_acc):
                    entry["oneVsRestAccuracy"] = ovr_acc[idx]

        return {
            "available": True,
            "source": "evaluation-report",
            "generatedAt": full.get("generatedAt"),
            "modelName": full.get("modelName", Config.MODEL_ARCH),
            "modelVersion": full.get("modelVersion", Config.MODEL_ARCH),
            "modelPath": full.get("modelPath"),
            "device": full.get("device", Config.DEFAULT_DEVICE or "cpu"),
            "inputSize": full.get("inputSize", Config.MODEL_INPUT_SIZE),
            "dataset": full.get("dataset"),
            "overall": overall,
            "perClass": per_class,
            "confusionMatrix": cm,
            "classDistribution": full.get("classDistribution"),
            "rocCurve": full.get("rocCurve"),
            "prCurve": full.get("prCurve"),
            "samples": full.get("samples"),
            "classificationReport": full.get("classificationReport"),
            "availability": {
                "rocCurve": bool(full.get("rocCurve")),
                "prCurve": bool(full.get("prCurve")),
                "samples": bool(full.get("samples")),
                "confusionMatrix": bool(cm),
                "classDistribution": bool(full.get("classDistribution")),
                "perClass": bool(per_class),
            },
            "instructions": full.get("instructions") or [],
        }

    metrics_doc = _read_json(metrics_path)
    if metrics_doc:
        payload = _normalise_from_training_metrics(metrics_doc)
        if payload:
            return payload

    # Nothing available at all — report a clear, actionable unavailable state.
    return {
        "available": False,
        "source": None,
        "generatedAt": None,
        "modelName": Config.MODEL_ARCH,
        "modelVersion": Config.MODEL_ARCH,
        "device": Config.DEFAULT_DEVICE or "cpu",
        "inputSize": Config.MODEL_INPUT_SIZE,
        "dataset": None,
        "overall": {},
        "perClass": [],
        "confusionMatrix": None,
        "classDistribution": None,
        "rocCurve": None,
        "prCurve": None,
        "samples": None,
        "availability": {
            "rocCurve": False,
            "prCurve": False,
            "samples": False,
            "confusionMatrix": False,
            "classDistribution": False,
            "perClass": False,
        },
        "instructions": GENERATE_INSTRUCTIONS,
    }
