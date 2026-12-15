"""Model evaluation for DR Vision AI — produces a traceable evaluation report.

This script does NOT train, modify or alter the AI model or its prediction
logic. It only:

  1. Loads the existing trained checkpoint.
  2. Runs the existing inference pipeline over the held-out labelled test set.
  3. Computes classification metrics, ROC curves, Precision-Recall curves and
     per-sample predictions from those real results.
  4. Writes ``data/model/evaluation_report.json`` for the admin dashboard.

Every number written here comes from actual labelled test images.

Usage:
    python -m app.scripts.evaluate_model
    python -m app.scripts.evaluate_model --dataset-root ../data/datasets/idrid
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sklearn.metrics import (
    accuracy_score, average_precision_score, classification_report, confusion_matrix,
    f1_score, precision_recall_curve, precision_score, recall_score,
    roc_auc_score, roc_curve,
)

from app.ai.inference import DR_CLASSES, ModelLoader
from app.ai.preprocessing import full_preprocess
from app.config import Config
from app.scripts.train_model import download_idrid, parse_idrid_splits

CLASS_NAMES = [c["label"] for c in DR_CLASSES]
NUM_CLASSES = Config.NUM_CLASSES


def _specificity_from_cm(cm: np.ndarray) -> np.ndarray:
    """One-vs-rest specificity per class, derived from the confusion matrix.

    specificity_c = TN_c / (TN_c + FP_c)
    where TN_c = total - (row_c + col_c) + TP_c.
    """
    total = cm.sum()
    spec = []
    for c in range(cm.shape[0]):
        tp = cm[c, c]
        fn = cm[c].sum() - tp
        fp = cm[:, c].sum() - tp
        tn = total - tp - fn - fp
        denom = tn + fp
        spec.append(float(tn / denom) if denom > 0 else 0.0)
    return np.array(spec, dtype=np.float64)


def _macro_ovr_specificity(cm: np.ndarray) -> float:
    """Macro-averaged one-vs-rest specificity (mean of per-class specificity)."""
    return float(_specificity_from_cm(cm).mean())


def _macro_ovr_sensitivity(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Macro-averaged one-vs-rest sensitivity (equivalently macro recall)."""
    vals = []
    for c in range(NUM_CLASSES):
        tp = int(np.sum((y_pred == c) & (y_true == c)))
        fn = int(np.sum((y_pred != c) & (y_true == c)))
        vals.append(tp / (tp + fn) if (tp + fn) else 0.0)
    return float(np.mean(vals))


def _balanced_accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    recalls = []
    for c in range(NUM_CLASSES):
        tp = int(np.sum((y_pred == c) & (y_true == c)))
        fn = int(np.sum((y_pred != c) & (y_true == c)))
        recalls.append(tp / (tp + fn) if (tp + fn) else 0.0)
    return float(np.mean(recalls))


def run_inference(items, batch_size: int = 8):
    """Run the existing inference pipeline over labelled items."""
    model, device = ModelLoader.load()
    y_true, y_pred, y_prob, confidences, files = [], [], [], [], []
    probs_all = []

    for idx in range(0, len(items), batch_size):
        batch = items[idx:idx + batch_size]
        tensors, labels = [], []
        for path, label in batch:
            tensor, _ = full_preprocess(path, size=Config.MODEL_INPUT_SIZE)
            tensors.append(tensor)
            labels.append(label)
        x = torch.stack(tensors).to(device)
        with torch.no_grad():
            logits = model(x)
            probs = torch.softmax(logits, dim=1)
        probs_np = probs.cpu().numpy()
        for (path, label), p in zip(batch, probs_np):
            y_true.append(int(label))
            y_pred.append(int(np.argmax(p)))
            y_prob.append([float(v) for v in p])
            confidences.append(float(np.max(p)))
            files.append(Path(path).name)
        probs_all.append(probs_np)
        print(f"[eval] {min(idx + batch_size, len(items))}/{len(items)} images processed")

    y_prob_arr = np.concatenate(probs_all, axis=0)
    return (
        np.array(y_true, dtype=np.int64),
        np.array(y_pred, dtype=np.int64),
        y_prob_arr,
        np.array(confidences, dtype=np.float64),
        files,
    )


def build_roc(y_true, y_prob):
    """Per-class ROC curve points and AUC (one-vs-rest)."""
    curves = []
    aucs = []
    for c in range(NUM_CLASSES):
        binary_true = (y_true == c).astype(np.int64)
        if binary_true.sum() == 0 or binary_true.sum() == len(binary_true):
            curves.append({"classId": c, "points": [], "auc": None})
            aucs.append(None)
            continue
        fpr, tpr, _ = roc_curve(binary_true, y_prob[:, c])
        auc = float(roc_auc_score(binary_true, y_prob[:, c]))
        curves.append({
            "classId": c,
            "auc": auc,
            "points": [{"fpr": float(f), "tpr": float(t)} for f, t in zip(fpr, tpr)],
        })
        aucs.append(auc)
    valid = [a for a in aucs if a is not None]
    macro_auc = float(np.mean(valid)) if valid else None
    return {"perClass": curves, "macroAuc": macro_auc}


def build_pr(y_true, y_prob):
    """Per-class Precision-Recall curve points and average precision."""
    curves = []
    aps = []
    for c in range(NUM_CLASSES):
        binary_true = (y_true == c).astype(np.int64)
        if binary_true.sum() == 0:
            curves.append({"classId": c, "points": [], "averagePrecision": None})
            aps.append(None)
            continue
        precision, recall, _ = precision_recall_curve(binary_true, y_prob[:, c])
        ap = float(average_precision_score(binary_true, y_prob[:, c]))
        curves.append({
            "classId": c,
            "averagePrecision": ap,
            "points": [{"recall": float(r), "precision": float(p)}
                       for r, p in zip(recall, precision)],
        })
        aps.append(ap)
    valid = [a for a in aps if a is not None]
    macro_ap = float(np.mean(valid)) if valid else None
    return {"perClass": curves, "macroAveragePrecision": macro_ap}


def evaluate(dataset_root: Path, batch_size: int = 8, output: Path | None = None):
    train_pool, test_items = parse_idrid_splits(dataset_root)
    if not test_items:
        raise RuntimeError(
            "No held-out test split found. The evaluation report requires the "
            "dataset's official testing set."
        )
    print(f"[eval] Held-out test images: {len(test_items)} (train pool: {len(train_pool)})")

    y_true, y_pred, y_prob, confidences, files = run_inference(test_items, batch_size)

    cm = confusion_matrix(y_true, y_pred, labels=list(range(NUM_CLASSES)))
    report = classification_report(
        y_true, y_pred, labels=list(range(NUM_CLASSES)),
        output_dict=True, zero_division=0,
    )
    spec = _specificity_from_cm(cm)
    macro_spec = _macro_ovr_specificity(cm)
    macro_sens = _macro_ovr_sensitivity(y_true, y_pred)
    balanced_acc = _balanced_accuracy(y_true, y_pred)

    per_class = []
    for c in range(NUM_CLASSES):
        cls = report.get(str(c), report.get(c, {}))
        per_class.append({
            "classId": c,
            "className": CLASS_NAMES[c],
            "precision": float(cls.get("precision", 0.0)),
            "recall": float(cls.get("recall", 0.0)),
            "sensitivity": float(cls.get("recall", 0.0)),
            "specificity": float(spec[c]),
            "f1": float(cls.get("f1-score", 0.0)),
            "support": int(cls.get("support", 0)),
        })

    correct = int((y_true == y_pred).sum())
    total = int(len(y_true))

    samples = [
        {
            "file": files[i],
            "trueLabel": CLASS_NAMES[int(y_true[i])],
            "trueClass": int(y_true[i]),
            "predictedLabel": CLASS_NAMES[int(y_pred[i])],
            "predictedClass": int(y_pred[i]),
            "confidence": round(float(confidences[i]), 6),
            "correct": bool(y_true[i] == y_pred[i]),
        }
        for i in range(total)
    ]

    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))
    macro_prec = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    macro_rec = float(recall_score(y_true, y_pred, average="macro", zero_division=0))

    try:
        macro_roc_auc = float(roc_auc_score(y_true, y_prob, multi_class="ovr", average="macro"))
    except ValueError:
        macro_roc_auc = None

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "modelName": Config.MODEL_ARCH,
        "modelVersion": Config.MODEL_ARCH,
        "modelPath": str(Config.MODEL_PATH),
        "device": ModelLoader.load()[1],
        "inputSize": Config.MODEL_INPUT_SIZE,
        "dataset": {
            "name": "IDRiD — B. Disease Grading",
            "path": str(dataset_root),
            "testSize": total,
            "trainPoolSize": len(train_pool),
            "numClasses": NUM_CLASSES,
            "classNames": CLASS_NAMES,
        },
        "overall": {
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "balancedAccuracy": balanced_acc,
            "precisionMacro": macro_prec,
            "recallMacro": macro_rec,
            "sensitivityMacro": macro_sens,
            "specificityMacro": macro_spec,
            "f1Macro": macro_f1,
            "f1Weighted": weighted_f1,
            "rocAucMacro": macro_roc_auc,
            "correctPredictions": correct,
            "incorrectPredictions": total - correct,
            "totalPredictions": total,
        },
        "perClass": per_class,
        "confusionMatrix": cm.tolist(),
        "classDistribution": [
            {"classId": c,
             "className": CLASS_NAMES[c],
             "support": int(np.sum(y_true == c)),
             "supportPercent": float(np.sum(y_true == c) / total * 100) if total else 0.0}
            for c in range(NUM_CLASSES)
        ],
        "rocCurve": build_roc(y_true, y_prob),
        "prCurve": build_pr(y_true, y_prob),
        "samples": samples,
        "classificationReport": report,
    }

    out_path = Path(output) if output else (Path(Config.DATA_DIR) / "model" / "evaluation_report.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"[eval] accuracy={payload['overall']['accuracy']:.4f} "
          f"f1_macro={payload['overall']['f1Macro']:.4f} "
          f"auc={payload['overall']['rocAucMacro']}")
    print(f"[eval] Saved evaluation report: {out_path}")
    return payload


def main():
    parser = argparse.ArgumentParser(description="Evaluate the trained DR Vision AI model")
    parser.add_argument("--dataset-root", type=str, default=None)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--output", type=str, default=None)
    args = parser.parse_args()

    root = Path(args.dataset_root) if args.dataset_root else download_idrid()
    evaluate(root, batch_size=args.batch_size,
             output=Path(args.output) if args.output else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
