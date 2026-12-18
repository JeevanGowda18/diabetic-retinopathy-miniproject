"""Train DR Vision AI (real inference pipeline).

Hardened training script (leakage-safe, reproducible, CPU/8GB-safe).

- Uses official IDRiD train/test split when present; test is untouched for final eval.
- Splits only train pool into train/val.
- Fixed seeds, early stopping, resume, safe checkpointing.
- NEVER overwrites the active backend model by default.
- Saves metrics/curves/confusion matrix/report/metadata to a run directory.

Usage:
  python -m app.scripts.train_model --dataset-root ../data/datasets/idrid --smoke
  python -m app.scripts.train_model --dataset-root ../data/datasets/idrid --epochs 25 --batch-size 4 --input-size 224
"""
import argparse
import json
import os
import platform
import random
import sys
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from torch.utils.data import DataLoader, Dataset

from app.ai.model import DRVisionAICNN
from app.ai.preprocessing import (
    clahe_equalize,
    denoise,
    pad_to_square,
    resize_with_aspect,
)
import cv2

from app.config import Config

SEED = 42
CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def _ram_snapshot():
    try:
        import psutil

        p = psutil.Process(os.getpid())
        vm = psutil.virtual_memory()
        return {
            "process_rss_mb": round(p.memory_info().rss / (1024 * 1024), 1),
            "system_total_mb": round(vm.total / (1024 * 1024), 1),
            "system_available_mb": round(vm.available / (1024 * 1024), 1),
            "system_used_percent": vm.percent,
        }
    except Exception as e:
        return {"error": str(e)}


def download_idrid():
    """Download the IDRiD grading dataset zip if not present."""
    root = Path(Config.BASE_DIR.parent / "data" / "datasets" / "idrid")
    zip_path = root / "idrid_grading.zip"
    if (root / "B. Disease Grading").exists() or (root.exists() and any(root.glob("*.csv"))):
        return root
    if zip_path.exists() and zip_path.stat().st_size > 0:
        # try to extract existing zip
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(root)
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
    """Locate the image folder that belongs to a label CSV."""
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
    for d in sorted([p for p in root.rglob("*") if p.is_dir()]):
        if any(d.glob("*.jpg")) or any(d.glob("*.png")):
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


def _read_csv(csv_path: Path):
    rows = []
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        header = f.readline().strip().replace("\ufeff", "").split(",")
        col = {name: i for i, name in enumerate(header)}
        grade_col = next((c for c in GRADE_COLS if c in col), None)
        id_col = next((c for c in ID_COLS if c in col), None)
        if grade_col is None or id_col is None:
            return []
        gi, ii = col[grade_col], col[id_col]
        for line in f:
            parts = line.rstrip("\n").rstrip("\r").split(",")
            if len(parts) <= max(gi, ii):
                continue
            rows.append((parts[ii].strip(), parts[gi].strip()))
    return rows


def parse_idrid_splits(root: Path):
    """Parse IDRiD labels into (train_items, test_items).

    Keeps the dataset's official training/testing split when present so the
    held-out test set is never mixed into training.
    """
    root = Path(root)
    train_items, test_items = [], []
    seen_paths = set()

    for csv in find_label_files(root):
        rows = _read_csv(csv)
        if not rows:
            continue
        stem = csv.name.lower()
        is_test = "test" in stem
        is_train = "train" in stem
        for image_id, grade_str in rows:
            try:
                grade = int(float(grade_str))
            except Exception:
                continue
            if grade < 0 or grade > 4:
                continue
            matches = []
            for folder in _find_image_dir(root, csv):
                for ext in IMAGE_EXTS:
                    cand = folder / f"{image_id}{ext}"
                    if cand.exists():
                        matches.append(cand)
                if matches:
                    break
            if not matches:
                # fall back to recursive search
                for ext in IMAGE_EXTS:
                    hits = list(root.rglob(f"{image_id}{ext}"))
                    if hits:
                        matches = [hits[0]]
                        break
            if not matches:
                continue
            path = str(matches[0])
            if path in seen_paths:
                continue
            seen_paths.add(path)
            (test_items if (is_test and not is_train) else train_items).append((path, grade))

    # If only one pool was discovered, keep it as train and leave test empty
    # so caller can do a split (non-IDRiD fallback). IDRiD case returns both.
    if not train_items and test_items:
        train_items, test_items = test_items, []
    return train_items, test_items


class FundusDataset(Dataset):
    def __init__(self, items, input_size=224, train=False):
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
    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"Cannot read image: {path}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img, _ = resize_with_aspect(img, size=size)
    img = pad_to_square(img, size=size)
    if train and np.random.rand() > 0.5:
        img = np.ascontiguousarray(np.fliplr(img))
    if train and np.random.rand() > 0.5:
        angle = float(np.random.uniform(-8, 8))
        m = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 1.0)
        img = cv2.warpAffine(img, m, (size, size), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    if train and np.random.rand() > 0.5:
        alpha = float(np.random.uniform(0.9, 1.1))  # contrast
        beta = float(np.random.uniform(-10, 10))    # brightness
        img = np.clip(alpha * img + beta, 0, 255).astype(np.uint8)
    img = clahe_equalize(img)
    img = denoise(img, strength=3)
    img = img.astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    img = (img - mean) / std
    return np.ascontiguousarray(img.transpose(2, 0, 1), dtype=np.float32)


def stratified_split(items, test_frac=0.15, val_frac=0.15, seed=SEED):
    rng = np.random.RandomState(seed)
    by_class = {}
    for p, g in items:
        by_class.setdefault(g, []).append((p, g))
    train, val, test = [], [], []
    for g, lst in sorted(by_class.items()):
        rng.shuffle(lst)
        n = len(lst)
        n_test = max(1, int(n * test_frac)) if n >= 10 and test_frac > 0 else 0
        n_val = max(1, int(n * val_frac)) if n >= 10 and val_frac > 0 else 0
        # ensure we don't consume all samples
        if n_test + n_val >= n:
            n_val = max(0, n - n_test - 1)
        test += lst[:n_test]
        val += lst[n_test:n_test + n_val]
        train += lst[n_test + n_val:]
    return train, val, test


def _compute_specificity(cm: np.ndarray):
    specs = {}
    total = cm.sum()
    for c in range(cm.shape[0]):
        tp = cm[c, c]
        fn = cm[c, :].sum() - tp
        fp = cm[:, c].sum() - tp
        tn = total - tp - fn - fp
        denom = tn + fp
        specs[str(c)] = float(tn / denom) if denom > 0 else 0.0
    return specs


def evaluate(model, loader, device, criterion=None):
    model.eval()
    y_true, y_pred, y_prob = [], [], []
    total_loss = 0.0
    n = 0
    with torch.no_grad():
        for x, y in loader:
            x = x.to(device)
            y = y.to(device)
            logits = model(x)
            if criterion is not None:
                loss = criterion(logits, y)
                bs = y.size(0)
                total_loss += float(loss.item()) * bs
                n += bs
            probs = torch.softmax(logits, dim=1)
            y_pred += logits.argmax(1).cpu().tolist()
            y_true += y.cpu().tolist()
            y_prob.append(probs.cpu().numpy())
    y_prob = np.concatenate(y_prob, axis=0) if y_prob else np.zeros((0, 5), dtype=np.float32)
    labels_all = list(range(5))
    cm = confusion_matrix(y_true, y_pred, labels=labels_all)
    spec = _compute_specificity(cm)
    report = classification_report(
        y_true, y_pred, labels=labels_all,
        target_names=[str(i) for i in labels_all],
        output_dict=True, zero_division=0,
    )
    per_class = {}
    for c in range(5):
        tp = int(cm[c, c])
        fn = int(cm[c, :].sum() - tp)
        fp = int(cm[:, c].sum() - tp)
        tn = int(cm.sum() - tp - fn - fp)
        sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        f1 = (2 * precision * sensitivity / (precision + sensitivity)) if (precision + sensitivity) > 0 else 0.0
        support = int(cm[c, :].sum())
        per_class[str(c)] = {
            "name": CLASS_NAMES[c],
            "precision": float(precision),
            "recall_sensitivity": float(sensitivity),
            "specificity": float(specificity),
            "f1": float(f1),
            "support": support,
        }
    try:
        roc_auc = float(roc_auc_score(y_true, y_prob, multi_class="ovr", average="macro"))
    except Exception:
        roc_auc = None
    pred_dist = {str(k): int(sum(1 for p in y_pred if p == k)) for k in range(5)}
    true_dist = {str(k): int(sum(1 for t in y_true if t == k)) for k in range(5)}
    metrics = {
        "loss": float(total_loss / max(n, 1)) if criterion is not None else None,
        "accuracy": float(accuracy_score(y_true, y_pred)) if y_true else 0.0,
        "balanced_accuracy": float(recall_score(y_true, y_pred, labels=labels_all, average="macro", zero_division=0)),
        "precision_macro": float(precision_score(y_true, y_pred, labels=labels_all, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, labels=labels_all, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, labels=labels_all, average="macro", zero_division=0)),
        "roc_auc_ovr_macro": roc_auc,
        "confusion_matrix": cm.tolist(),
        "classification_report": report,
        "per_class": per_class,
        "pred_distribution": pred_dist,
        "true_distribution": true_dist,
        "n": int(len(y_true)),
    }
    return metrics, y_true, y_pred


def _plot_training_curves(history, out_path: Path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    epochs = [h['epoch'] for h in history]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].plot(epochs, [h['train_loss'] for h in history], label='train_loss')
    axes[0].plot(epochs, [h['val_loss'] for h in history], label='val_loss')
    axes[0].set_title('Loss'); axes[0].set_xlabel('Epoch'); axes[0].legend(); axes[0].grid(True, alpha=0.3)
    axes[1].plot(epochs, [h['train_acc'] for h in history], label='train_acc')
    axes[1].plot(epochs, [h['val_accuracy'] for h in history], label='val_acc')
    axes[1].plot(epochs, [h['val_f1_macro'] for h in history], label='val_f1_macro')
    axes[1].set_title('Accuracy / Macro F1'); axes[1].set_xlabel('Epoch'); axes[1].legend(); axes[1].grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def _plot_confusion_matrix(cm, out_path: Path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    cm = np.array(cm)
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(cm, cmap='Blues')
    ax.set_xticks(range(5)); ax.set_yticks(range(5))
    ax.set_xticklabels(CLASS_NAMES, rotation=30, ha='right')
    ax.set_yticklabels(CLASS_NAMES)
    ax.set_xlabel('Predicted'); ax.set_ylabel('True')
    ax.set_title('Confusion Matrix (Official/held-out Test Set)')
    for i in range(5):
        for j in range(5):
            ax.text(j, i, str(cm[i, j]), ha='center', va='center', color='black')
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def _safe_resolve_under(base: Path, target: Path) -> Path:
    base = base.resolve()
    target = target.resolve()
    try:
        target.relative_to(base)
    except Exception as e:
        raise ValueError(f'Refusing path outside allowed base {base}: {target}') from e
    return target


def train_model(args):
    set_seed(args.seed)
    run_started = time.time()
    started_at = datetime.now(timezone.utc).isoformat()

    # Resolve dataset
    if args.dataset_root:
        root = Path(args.dataset_root)
    else:
        root = download_idrid()
    if not root.exists():
        raise FileNotFoundError(f'Dataset root not found: {root}')

    # Output dir (never the active model path)
    project_root = Path(Config.BASE_DIR).resolve().parent
    runs_root = (project_root / 'data' / 'model' / 'runs').resolve()
    runs_root.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or datetime.now().strftime(f"baseline_cnn_%Y%m%d_%H%M%S_seed{args.seed}")
    out_dir = Path(args.output_dir).resolve() if args.output_dir else (runs_root / run_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Safety: never write checkpoints into active model file location
    active_model_path = Path(Config.MODEL_PATH).resolve()
    if out_dir == active_model_path.parent and args.output_dir:
        # allow explicit dir, but still never overwrite active file name
        pass

    print(f"[train] Run ID: {run_id}")
    print(f"[train] Output dir: {out_dir}")
    print(f"[train] Active model (WILL NOT be overwritten): {active_model_path}")

    # Load labels/splits
    train_pool, test_items = parse_idrid_splits(root)
    print(f"[train] Loaded {len(train_pool)} train-pool images, {len(test_items)} held-out test images.")
    if len(train_pool) < 20:
        raise RuntimeError(f"Too few labelled images ({len(train_pool)}) for training.")

    if test_items:
        # Leakage-safe: official held-out test is untouched; split only train pool into train/val.
        train_items, val_items, _ = stratified_split(train_pool, test_frac=0.0, val_frac=args.val_frac, seed=args.seed)
    else:
        # Fallback for non-IDRiD layouts: create a held-out test split once.
        train_items, val_items, test_items = stratified_split(train_pool, test_frac=args.test_frac, val_frac=args.val_frac, seed=args.seed)
        print("[train] WARNING: No official test split found; created an internal held-out test split. Do not reuse it for tuning.")

    # smoke mode trims for speed but keeps split logic
    if args.smoke:
        rng = random.Random(args.seed)
        def _take(items, n):
            if len(items) <= n: return items
            idx = list(range(len(items))); rng.shuffle(idx); return [items[i] for i in idx[:n]]
        train_items = _take(train_items, min(len(train_items), args.smoke_train))
        val_items = _take(val_items, min(len(val_items), args.smoke_val))
        test_items = _take(test_items, min(len(test_items), args.smoke_test))
        print(f"[train] SMOKE MODE: train={len(train_items)} val={len(val_items)} test={len(test_items)}")

    # Hard leakage checks
    train_paths = set(p for p, _ in train_items)
    val_paths = set(p for p, _ in val_items)
    test_paths = set(p for p, _ in test_items)
    if train_paths & val_paths or train_paths & test_paths or val_paths & test_paths:
        raise RuntimeError('Data leakage detected: overlap between train/val/test splits.')

    def dist(items):
        c = Counter(g for _, g in items)
        return {str(k): int(c.get(k, 0)) for k in range(5)}

    print(f"[train] Split: train={len(train_items)} val={len(val_items)} test={len(test_items)}")
    print(f"[train] Train distribution: {dist(train_items)}")
    print(f"[train] Val   distribution: {dist(val_items)}")
    print(f"[train] Test  distribution: {dist(test_items)}")

    ds_train = FundusDataset(train_items, args.input_size, train=True)
    ds_val = FundusDataset(val_items, args.input_size, train=False)
    ds_test = FundusDataset(test_items, args.input_size, train=False)

    device = 'cuda' if (torch.cuda.is_available() and not args.cpu) else 'cpu'
    if args.cpu:
        device = 'cpu'
    num_workers = 0 if device == 'cpu' else min(2, args.num_workers)
    pin_memory = False if device == 'cpu' else True

    loader_train = DataLoader(ds_train, batch_size=args.batch_size, shuffle=True, num_workers=num_workers, pin_memory=pin_memory)
    loader_val = DataLoader(ds_val, batch_size=args.batch_size, shuffle=False, num_workers=num_workers, pin_memory=pin_memory)
    loader_test = DataLoader(ds_test, batch_size=args.batch_size, shuffle=False, num_workers=num_workers, pin_memory=pin_memory)

    model = DRVisionAICNN(num_classes=5).to(device)
    params_total = sum(p.numel() for p in model.parameters())
    params_trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)

    counts = np.array([max(1, sum(1 for _, g in train_items if g == i)) for i in range(5)], dtype=np.float64)
    class_weights = torch.tensor((len(train_items) / (5.0 * counts)), dtype=torch.float32).to(device)
    print(f"[train] Class weights: {class_weights.detach().cpu().tolist()}")

    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='max', factor=0.5, patience=2)

    ckpt_best = out_dir / 'checkpoint_best.pth'
    ckpt_last = out_dir / 'checkpoint_last.pth'
    start_epoch = 1
    best_score = -1.0
    best_epoch = 0
    epochs_no_improve = 0
    history = []

    resume_path = Path(args.resume) if args.resume else (ckpt_last if ckpt_last.exists() and args.auto_resume else None)
    if resume_path and resume_path.exists():
        print(f"[train] Resuming from {resume_path}")
        payload = torch.load(resume_path, map_location=device, weights_only=True)
        state = payload.get('model_state_dict') or payload.get('state_dict')
        if state is None:
            raise RuntimeError('Resume checkpoint missing model state')
        model.load_state_dict(state)
        if payload.get('optimizer_state_dict'):
            optimizer.load_state_dict(payload['optimizer_state_dict'])
        if payload.get('scheduler_state_dict'):
            try: scheduler.load_state_dict(payload['scheduler_state_dict'])
            except Exception: pass
        start_epoch = int(payload.get('epoch', 0)) + 1
        best_score = float(payload.get('best_score', -1.0))
        best_epoch = int(payload.get('best_epoch', 0))
        epochs_no_improve = int(payload.get('epochs_no_improve', 0))
        history = payload.get('history', [])
        print(f"[train] Resumed at epoch {start_epoch}, best_score={best_score}, best_epoch={best_epoch}")

    # Save run config early
    config = {
        'run_id': run_id,
        'seed': args.seed,
        'dataset_root': str(root),
        'input_size': args.input_size,
        'batch_size': args.batch_size,
        'epochs': args.epochs,
        'lr': args.lr,
        'weight_decay': args.weight_decay,
        'val_frac': args.val_frac,
        'test_frac': args.test_frac,
        'patience': args.patience,
        'num_workers': num_workers,
        'device': device,
        'model_arch': Config.MODEL_ARCH,
        'num_classes': 5,
        'class_names': CLASS_NAMES,
        'smoke': bool(args.smoke),
    }
    (out_dir / 'run_config.json').write_text(json.dumps(config, indent=2), encoding='utf-8')

    max_epochs = args.epochs
    log_lines = []
    def log(msg):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        log_lines.append(line)

    log(f"Starting training. device={device} params={params_total} train={len(train_items)} val={len(val_items)} test={len(test_items)}")
    log(f"RAM at start: {_ram_snapshot()}")

    for epoch in range(start_epoch, max_epochs + 1):
        epoch_start = time.time()
        model.train()
        total_loss = 0.0
        n = 0
        correct = 0
        for batch_i, (x, y) in enumerate(loader_train, 1):
            x = x.to(device); y = y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            bs = y.size(0)
            total_loss += float(loss.item()) * bs
            n += bs
            correct += int((logits.argmax(1) == y).sum().item())
            if batch_i % max(1, args.log_every) == 0 or batch_i == len(loader_train):
                rss = _ram_snapshot().get('process_rss_mb')
                log(f"epoch {epoch}/{max_epochs} batch {batch_i}/{len(loader_train)} loss={total_loss/max(n,1):.4f} acc={correct/max(n,1):.4f} rss_mb={rss}")

        train_loss = total_loss / max(n, 1)
        train_acc = correct / max(n, 1)
        val_metrics, _, _ = evaluate(model, loader_val, device, criterion=criterion)
        scheduler.step(val_metrics['f1_macro'])
        epoch_seconds = time.time() - epoch_start

        row = {
            'epoch': epoch,
            'train_loss': float(train_loss),
            'train_acc': float(train_acc),
            'val_loss': float(val_metrics['loss']) if val_metrics['loss'] is not None else None,
            'val_accuracy': val_metrics['accuracy'],
            'val_balanced_accuracy': val_metrics['balanced_accuracy'],
            'val_precision_macro': val_metrics['precision_macro'],
            'val_recall_macro': val_metrics['recall_macro'],
            'val_f1_macro': val_metrics['f1_macro'],
            'val_roc_auc_ovr_macro': val_metrics['roc_auc_ovr_macro'],
            'lr': float(optimizer.param_groups[0]['lr']),
            'epoch_seconds': round(epoch_seconds, 2),
            'process_rss_mb': _ram_snapshot().get('process_rss_mb'),
        }
        history.append(row)
        log(f"epoch {epoch} done train_loss={train_loss:.4f} train_acc={train_acc:.4f} val_loss={val_metrics['loss']:.4f} val_acc={val_metrics['accuracy']:.4f} val_f1={val_metrics['f1_macro']:.4f} val_bal_acc={val_metrics['balanced_accuracy']:.4f} lr={row['lr']:.6g} time={epoch_seconds:.1f}s")

        score = float(val_metrics['f1_macro'])
        improved = score > best_score
        if improved:
            best_score = score
            best_epoch = epoch
            epochs_no_improve = 0
            torch.save({
                'state_dict': model.state_dict(),
                'model_arch': Config.MODEL_ARCH,
                'num_classes': 5,
                'input_size': args.input_size,
                'class_names': CLASS_NAMES,
                'seed': args.seed,
                'best_epoch': best_epoch,
                'best_val_f1_macro': best_score,
                'run_id': run_id,
                'note': 'Best-by-validation-macro-F1. Not auto-activated.',
            }, ckpt_best)
            log(f"  saved BEST checkpoint: {ckpt_best}")
        else:
            epochs_no_improve += 1
            log(f"  no improvement ({epochs_no_improve}/{args.patience})")

        torch.save({
            'epoch': epoch,
            'model_state_dict': model.state_dict(),
            'optimizer_state_dict': optimizer.state_dict(),
            'scheduler_state_dict': scheduler.state_dict(),
            'best_score': best_score,
            'best_epoch': best_epoch,
            'epochs_no_improve': epochs_no_improve,
            'history': history,
            'config': config,
        }, ckpt_last)
        (out_dir / 'training_history.json').write_text(json.dumps(history, indent=2), encoding='utf-8')
        (out_dir / 'training_log.txt').write_text('\n'.join(log_lines) + '\n', encoding='utf-8')

        if epochs_no_improve >= args.patience:
            log(f"Early stopping at epoch {epoch} (best epoch {best_epoch}, best val_f1_macro={best_score:.4f})")
            break

    training_seconds = time.time() - run_started

    # Final evaluation on untouched held-out test using BEST checkpoint
    if not ckpt_best.exists():
        # smoke/edge case: save current as best
        torch.save({'state_dict': model.state_dict(), 'model_arch': Config.MODEL_ARCH, 'num_classes':5, 'input_size':args.input_size, 'class_names':CLASS_NAMES, 'seed':args.seed, 'best_epoch':best_epoch, 'best_val_f1_macro':best_score, 'run_id':run_id}, ckpt_best)
    best_payload = torch.load(ckpt_best, map_location=device, weights_only=True)
    best_model = DRVisionAICNN(num_classes=5).to(device)
    best_state = best_payload.get('state_dict') or best_payload.get('model_state_dict')
    best_model.load_state_dict(best_state)
    best_model.eval()

    val_best_metrics, _, _ = evaluate(best_model, loader_val, device, criterion=criterion)
    test_metrics, y_true, y_pred = evaluate(best_model, loader_test, device, criterion=criterion)

    # Artifacts
    _plot_training_curves(history, out_dir / 'training_history.png')
    _plot_confusion_matrix(test_metrics['confusion_matrix'], out_dir / 'confusion_matrix.png')
    (out_dir / 'classification_report.json').write_text(json.dumps(test_metrics['classification_report'], indent=2), encoding='utf-8')
    (out_dir / 'per_class_metrics.json').write_text(json.dumps(test_metrics['per_class'], indent=2), encoding='utf-8')

    summary = {
        'run_id': run_id,
        'started_at': started_at,
        'finished_at': datetime.now(timezone.utc).isoformat(),
        'training_seconds': round(training_seconds, 2),
        'training_minutes': round(training_seconds / 60, 2),
        'hardware': {
            'platform': platform.platform(),
            'processor': platform.processor(),
            'python': sys.version,
            'torch': torch.__version__,
            'cuda_available': torch.cuda.is_available(),
            'device_used': device,
        },
        'ram_start': _ram_snapshot(),
        'config': config,
        'dataset': {
            'root': str(Path(root).resolve()),
            'official_test_untouched': bool(test_items),
            'train_size': len(train_items),
            'val_size': len(val_items),
            'test_size': len(test_items),
            'train_distribution': dist(train_items),
            'val_distribution': dist(val_items),
            'test_distribution': dist(test_items),
            'overlap_train_val': len(train_paths & val_paths),
            'overlap_train_test': len(train_paths & test_paths),
            'overlap_val_test': len(val_paths & test_paths),
        },
        'model': {'params_total': params_total, 'params_trainable': params_trainable, 'class_weights': class_weights.detach().cpu().tolist()},
        'selection': {'best_epoch': best_epoch, 'best_val_f1_macro': best_score, 'epochs_ran': len(history), 'early_stopped': epochs_no_improve >= args.patience},
        'final_val_metrics_best_ckpt': {k: v for k, v in val_best_metrics.items() if k != 'classification_report'},
        'final_test_metrics_untouched': {k: v for k, v in test_metrics.items() if k != 'classification_report'},
        'artifacts': {
            'checkpoint_best': str(ckpt_best.resolve()),
            'checkpoint_last': str(ckpt_last.resolve()),
            'metrics_json': str((out_dir / 'metrics.json').resolve()),
            'model_metadata_json': str((out_dir / 'model_metadata.json').resolve()),
            'classification_report_json': str((out_dir / 'classification_report.json').resolve()),
            'per_class_metrics_json': str((out_dir / 'per_class_metrics.json').resolve()),
            'confusion_matrix_png': str((out_dir / 'confusion_matrix.png').resolve()),
            'training_history_png': str((out_dir / 'training_history.png').resolve()),
            'training_history_json': str((out_dir / 'training_history.json').resolve()),
            'training_log_txt': str((out_dir / 'training_log.txt').resolve()),
            'run_config_json': str((out_dir / 'run_config.json').resolve()),
        },
        'safety': {
            'active_model_not_modified': True,
            'active_model_path': str(active_model_path),
            'active_model_exists': active_model_path.exists(),
            'active_model_size': active_model_path.stat().st_size if active_model_path.exists() else None,
        },
        'limitations': [
            'Small IDRiD dataset; test support is tiny for some classes (Mild/Proliferative).',
            'Single split; results unstable and not clinical evidence.',
            'CPU-only baseline CNN; not a calibrated clinical probability model.',
        ],
    }
    (out_dir / 'metrics.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (out_dir / 'model_metadata.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (out_dir / 'training_log.txt').write_text('\n'.join(log_lines) + '\n', encoding='utf-8')

    print('[train] DONE')
    print(f"[train] best_epoch={best_epoch} best_val_f1_macro={best_score:.4f}")
    print(f"[train] test_accuracy={test_metrics['accuracy']:.4f} test_macro_f1={test_metrics['f1_macro']:.4f} test_bal_acc={test_metrics['balanced_accuracy']:.4f}")
    print(f"[train] artifacts={out_dir}")
    print(f"[train] ACTIVE_MODEL_UNCHANGED={active_model_path}")
    return summary


def main():
    parser = argparse.ArgumentParser(description='Train DR Vision AI model (hardened, leakage-safe)')
    parser.add_argument('--dataset-root', type=str, default=None)
    parser.add_argument('--output-dir', type=str, default=None, help='Run output dir. Default: data/model/runs/<run_id> (never active model path)')
    parser.add_argument('--run-id', type=str, default=None)
    parser.add_argument('--epochs', type=int, default=25)
    parser.add_argument('--batch-size', type=int, default=4)
    parser.add_argument('--lr', type=float, default=1e-3)
    parser.add_argument('--weight-decay', type=float, default=1e-4)
    parser.add_argument('--input-size', type=int, default=224)
    parser.add_argument('--test-frac', type=float, default=0.15, help='Used only when no official test split exists')
    parser.add_argument('--val-frac', type=float, default=0.15)
    parser.add_argument('--seed', type=int, default=SEED)
    parser.add_argument('--patience', type=int, default=7)
    parser.add_argument('--num-workers', type=int, default=0)
    parser.add_argument('--cpu', action='store_true', help='Force CPU')
    parser.add_argument('--resume', type=str, default=None, help='Path to checkpoint_last.pth to resume')
    parser.add_argument('--auto-resume', action='store_true', help='Resume from output-dir/checkpoint_last.pth if present')
    parser.add_argument('--log-every', type=int, default=20)
    parser.add_argument('--smoke', action='store_true', help='Fast smoke run (small subset, 1 epoch)')
    parser.add_argument('--smoke-train', type=int, default=64)
    parser.add_argument('--smoke-val', type=int, default=24)
    parser.add_argument('--smoke-test', type=int, default=24)
    args = parser.parse_args()

    if args.smoke:
        args.epochs = min(args.epochs, 1)
        args.batch_size = min(args.batch_size, 4)
        args.input_size = min(args.input_size, 224)
        args.patience = min(args.patience, 2)
    if args.dataset_root is None:
        args.dataset_root = str(download_idrid())
    os.makedirs(args.output_dir, exist_ok=True) if args.output_dir else None

    train_model(args)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
