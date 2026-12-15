"""Train DR Vision AI (real inference pipeline).

Dataset: IDRiD (Indian Diabetic Retinopathy Image Dataset) — public, Zenodo.
Steps:
  1. Load labelled images (train/val/test) from the extracted dataset.
  2. Preprocessing identical to inference (CLAHE, resize).
  3. Train the CNN with AdamW + class weights + augmentation.
  4. Evaluate with accuracy, per-class precision/recall/F1/sensitivity/
     specificity, confusion matrix and ROC-AUC.
  5. Save checkpoint + metrics JSON.

Usage:
    python scripts/train_model.py --dataset-root ../data/datasets/idrid
    python scripts/train_model.py --epochs 2 --batch-size 16 (smoke test)
"""
import argparse
import json
import random
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    f1_score, precision_score, recall_score, roc_auc_score,
)
from torch.utils.data import DataLoader, Dataset

from app.ai.model import DRVisionAICNN
from app.ai.preprocessing import (
    clahe_equalize, denoise, pad_to_square, resize_with_aspect,
)
from app.config import Config
from app.ai.gradcam import _find_target_layer

SEED = 1337


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def download_idrid():
    """Download the IDRiD grading dataset zip if not present."""
    root = Path(Config.BASE_DIR.parent / "data" / "datasets" / "idrid")
    zip_path = root / "idrid_grading.zip"
    if root.exists() and any(root.glob("*.csv")) or zip_path.exists():
        return root
    root.mkdir(parents=True, exist_ok=True)
    url = "https://zenodo.org/api/records/17219542/files/B.%20Disease%20Grading.zip/content"
    import urllib.request
    print(f"[train] Downloading IDRiD grading dataset to {zip_path} ...")
    urllib.request.urlretrieve(url, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(root)
    return root


def find_label_files(root: Path):
    from pathlib import Path
    for p in root.rglob("*.csv"):
        yield p
    for p in root.rglob("*.xlsx"):
        yield p


GRADE_COLS = [
    "Retinopathy grade", "DR Grade", "Disease Grade", "Grade", "Label",
    "grade", "label", "dr_grade", "class", "DR",
]
ID_COLS = ["Image name", "Image", "image_id", "image", "ID", "id", "image_name"]
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp")


def _find_image_dir(root: Path, csv_path: Path):
    """Locate the image folder that belongs to a label CSV.

    IDRiD ships "a. Training Set" and "b. Testing Set"; other layouts keep
    images next to the CSVs. The match is driven by the CSV file name.
    """
    stem = csv_path.name.lower()
    want_train = "training" in stem or "train" in stem
    want_test = "testing" in stem or "test" in stem

    candidates = [
        root / "1. Original Images" / "a. Training Set",
        root / "1. Original Images" / "b. Testing Set",
        root / "Training set",
        root / "Testing set",
        root / "train",
        root / "test",
        root,
    ]
    # Also pick up any directory that literally contains images for this split.
    for d in sorted([p for p in root.rglob("*") if p.is_dir()]):
        if any(d.glob("*.jpg")):
            candidates.append(d)

    seen = set()
    ordered = []
    for c in candidates:
        key = str(c).lower()
        if key in seen or not c.exists():
            continue
        seen.add(key)
        low = c.name.lower()
        is_train_dir = "training" in low or low == "train"
        is_test_dir = "testing" in low or low == "test"
        if want_train and is_test_dir and not is_train_dir:
            continue
        if want_test and is_train_dir and not is_test_dir:
            continue
        ordered.append(c)
    return ordered


def _read_label_csv(csv_path: Path):
    """Return {image_stem: grade} from an IDRiD-style grading CSV."""
    import pandas as pd

    try:
        df = pd.read_csv(csv_path, dtype=str, engine="python")
    except Exception:
        return {}
    cols = {str(c).strip(): c for c in df.columns}
    grade_col = next((cols[c] for c in GRADE_COLS if c in cols), None)
    id_col = next((cols[c] for c in ID_COLS if c in cols), None)
    if grade_col is None or id_col is None:
        return {}
    out = {}
    for _, row in df.iterrows():
        name = str(row[id_col]).strip()
        if not name or name.lower() == "nan":
            continue
        try:
            grade = int(float(str(row[grade_col]).strip()))
        except (TypeError, ValueError):
            continue
        if grade not in range(5):
            continue
        stem = Path(name).stem
        out[stem] = grade
    return out


def parse_idrid_splits(root: Path):
    """Parse IDRiD labels into (train_items, test_items).

    Keeps the dataset's official training/testing split when present so the
    held-out test set is genuinely unseen. Falls back to a stratified split
    of everything when only one label file exists.
    """
    label_files = [p for p in find_label_files(root) if "macular" not in p.name.lower()]
    if not label_files:
        raise FileNotFoundError(
            f"No grading label files found under {root}. "
            "Please unzip the dataset or point --dataset-root at an extracted folder."
        )

    train_items, test_items = [], []
    matched = 0
    for lf in label_files:
        labels = _read_label_csv(lf)
        if not labels:
            continue
        stem_lower = lf.name.lower()
        is_test = ("testing" in stem_lower or "test" in stem_lower) and "training" not in stem_lower
        buckets = _find_image_dir(root, lf)
        found_for_file = 0
        for img_dir in buckets:
            for stem, grade in labels.items():
                path = None
                for ext in IMAGE_EXTS:
                    cand = img_dir / (stem + ext)
                    if cand.exists():
                        path = cand
                        break
                if path is None:
                    continue
                (test_items if is_test else train_items).append((str(path), grade))
                found_for_file += 1
            # Stop once this label file's images have been resolved.
            if found_for_file >= len(labels):
                break
        matched += found_for_file

    if not train_items and not test_items:
        raise RuntimeError(f"Could not match labels to images under {root}.")

    if not train_items:
        # Only test labels available: use them as the whole pool.
        train_items, test_items = test_items, []
    return train_items, test_items


class FundusDataset(Dataset):
    def __init__(self, items, input_size=384, train=False):
        self.items = items
        self.input_size = input_size
        self.train = train
        self.labels = [g for _, g in items]

    def __len__(self):
        return len(self.items)

    def __getitem__(self, idx):
        path, label = self.items[idx]
        img = _load_resize(path, self.input_size, train=self.train)
        x = torch.from_numpy(img.astype(np.float32))
        if x.dim() == 2:
            x = x.unsqueeze(0)
        return x, torch.tensor(label, dtype=torch.long)


def _load_resize(path, size, train=False):
    import cv2
    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"Cannot read image: {path}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img, _ = resize_with_aspect(img, size=size)
    img = pad_to_square(img, size=size)
    if train and np.random.rand() > 0.5:
        img = np.ascontiguousarray(np.fliplr(img))
    if train:
        # Random mild rotation/shift (small changes only)
        if np.random.rand() > 0.5:
            angle = np.random.uniform(-3, 3)
            import cv2
            m = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 1.0)
            img = cv2.warpAffine(img, m, (size, size), flags=cv2.INTER_CUBIC)
    img = clahe_equalize(img)
    img = denoise(img, strength=3)
    img = img / 255.0
    mean = np.array([0.485, 0.456, 0.406])
    std = np.array([0.229, 0.224, 0.225])
    img = (img - mean) / std
    return np.ascontiguousarray(img.transpose(2, 0, 1))


def stratified_split(items, test_frac=0.15, val_frac=0.15, seed=SEED):
    rng = np.random.RandomState(seed)
    by_class = {}
    for p, g in items:
        by_class.setdefault(g, []).append((p, g))
    train, val, test = [], [], []
    for g, lst in sorted(by_class.items()):
        rng.shuffle(lst)
        n = len(lst)
        n_test = max(1, int(n * test_frac)) if n >= 10 else 0
        n_val = max(1, int(n * val_frac)) if n >= 15 else 0
        test += lst[:n_test]
        val += lst[n_test:n_test + n_val]
        train += lst[n_test + n_val:]
    return train, val, test


def evaluate(model, loader, device):
    model.eval()
    y_true, y_pred, y_prob = [], [], []
    with torch.no_grad():
        for x, y in loader:
            logits = model(x.to(device))
            probs = torch.softmax(logits, dim=1)
            y_pred += logits.argmax(1).cpu().tolist()
            y_true += y.tolist()
            y_prob.append(probs.cpu())
    y_prob = torch.cat(y_prob).numpy()
    metrics = {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision_macro": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "confusionMatrix": confusion_matrix(y_true, y_pred).tolist(),
        "classificationReport": classification_report(y_true, y_pred, output_dict=True, zero_division=0),
        "rocAuc": float(roc_auc_score(y_true, y_prob, multi_class="ovr", average="macro")),
        "perClass": {
            str(c): {
                "precision": float(precision_score(y_true, y_pred, labels=[c], average="macro", zero_division=0)),
                "recall": float(recall_score(y_true, y_pred, labels=[c], average="macro", zero_division=0)),
                "f1": float(f1_score(y_true, y_pred, labels=[c], average="macro", zero_division=0)),
                "support": int(sum(1 for t in y_true if t == c)),
            }
            for c in range(5)
        },
    }
    return metrics, y_true, y_pred


def train_model(args):
    set_seed(args.seed)
    if args.dataset_root:
        root = Path(args.dataset_root)
    else:
        root = download_idrid()
    print(f"[train] Loading labels from {root} ...")
    train_pool, test_items = parse_idrid_splits(root)
    print(f"[train] Loaded {len(train_pool)} train-pool images, {len(test_items)} held-out test images.")
    if len(train_pool) < 50:
        raise RuntimeError(f"Too few labelled images ({len(train_pool)}) for training.")

    if test_items:
        train, val, _ = stratified_split(train_pool, test_frac=0.0, val_frac=args.val_frac)
    else:
        train, val, test_items = stratified_split(train_pool, args.test_frac, args.val_frac)
    test = test_items

    print(f"[train] Split: train={len(train)} val={len(val)} test={len(test)}")
    print(f"[train] Train distribution: {dict(sorted(Counter(g for _, g in train).items()))}")
    print(f"[train] Test  distribution: {dict(sorted(Counter(g for _, g in test).items()))}")

    ds_train = FundusDataset(train, args.input_size, train=True)
    ds_val = FundusDataset(val, args.input_size, train=False)
    ds_test = FundusDataset(test, args.input_size, train=False)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = DRVisionAICNN(num_classes=5).to(device)
    target = _find_target_layer(model)
    print(f"[train] Grad-CAM target layer: {target}")

    counts = np.array([max(1, ds_train.labels.count(i)) for i in range(5)], dtype=np.float64)
    class_weights = torch.tensor(
        (counts.sum() / (len(counts) * counts)) ** 0.5, dtype=torch.float32
    ).to(device)
    print(f"[train] Class weights: {class_weights.tolist()}")
    optimizer = optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs, eta_min=1e-6)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights, label_smoothing=0.05)

    loader_train = DataLoader(ds_train, batch_size=args.batch_size, shuffle=True, num_workers=0, pin_memory=False)
    loader_val = DataLoader(ds_val, batch_size=args.batch_size, shuffle=False, num_workers=0)

    best_score = -1
    best_path = Path(Config.MODEL_PATH)
    best_path.parent.mkdir(parents=True, exist_ok=True)
    history = []
    for epoch in range(args.epochs):
        model.train()
        running = 0.0
        for x, y in loader_train:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            loss = loss_fn(logits, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            running += loss.item()
        train_loss = running / max(1, len(loader_train))
        metrics_val, _, _ = evaluate(model, loader_val, device)
        scheduler.step()
        history.append({"epoch": epoch + 1, "trainLoss": train_loss, "valAccuracy": metrics_val["accuracy"]})
        print(f"[train] Epoch {epoch+1}/{args.epochs} | loss={train_loss:.4f} | val_acc={metrics_val['accuracy']:.4f}")
        if metrics_val["accuracy"] > best_score:
            best_score = metrics_val["accuracy"]
            torch.save(model.state_dict(), best_path)

    print("[train] Loading best checkpoint ...")
    model.load_state_dict(torch.load(best_path, map_location=device, weights_only=True))

    metrics, y_true, y_pred = evaluate(model, DataLoader(ds_test, batch_size=args.batch_size, shuffle=False, num_workers=0), device)
    print(f"[train] Test metrics: accuracy={metrics['accuracy']:.4f} f1_macro={metrics['f1_macro']:.4f} auc={metrics['rocAuc']:.4f}")

    out = Config.BASE_DIR.parent / "data" / "model"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "metrics.json", "w") as f:
        json.dump({"metrics": metrics, "history": history, "classWeights": class_weights.tolist(),
                   "dataset": str(root), "trainSize": len(train), "valSize": len(val), "testSize": len(test)}, f, indent=2)

    print(f"[train] Saved checkpoint: {best_path}")
    print(f"[train] Saved metrics: {out / 'metrics.json'}")
    return model


def main():
    parser = argparse.ArgumentParser(description="Train DR Vision AI model")
    parser.add_argument("--dataset-root", type=str, default=None)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--input-size", type=int, default=384)
    parser.add_argument("--test-frac", type=float, default=0.15)
    parser.add_argument("--val-frac", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    if args.dataset_root is None:
        args.dataset_root = download_idrid()
    train_model(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
