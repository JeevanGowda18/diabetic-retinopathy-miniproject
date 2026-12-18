import argparse, csv, hashlib, json, os, platform, random, shutil, sys, time
from collections import Counter, defaultdict
from datetime import datetime, timezone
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
from torchvision import models

# Make backend importable
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.ai.preprocessing import clahe_equalize, denoise, pad_to_square, resize_with_aspect
from app.config import Config

SEED = 42
CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp'}

def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

def sha256_file(p: Path):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()

def ram_snapshot():
    try:
        import psutil
        proc = psutil.Process(os.getpid())
        vm = psutil.virtual_memory()
        return {
            'process_rss_mb': round(proc.memory_info().rss/1024/1024,1),
            'system_total_mb': round(vm.total/1024/1024,1),
            'system_available_mb': round(vm.available/1024/1024,1),
            'system_used_percent': vm.percent,
        }
    except Exception as e:
        return {'error': str(e)}

def read_label_csv(csv_path: Path):
    rows = []
    with csv_path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # normalize keys
            norm = {k.strip().lower(): (v.strip() if isinstance(v,str) else v) for k,v in row.items()}
            # image id
            img_id = None
            for k in ['image name','image','image_id','id','image_name']:
                if k in norm and norm[k]: img_id = norm[k]; break
            grade = None
            for k in ['retinopathy grade','retinopathy_grade','dr grade','grade','label','class']:
                if k in norm and norm[k] != '': 
                    try: grade = int(float(norm[k]))
                    except: grade = None
                    break
            if img_id is None or grade is None:
                continue
            rows.append({'image_id': img_id, 'grade': grade, 'source_csv': str(csv_path)})
    return rows

def find_image(image_dir: Path, image_id: str):
    for ext in ['.jpg','.JPG','.png','.PNG','.jpeg','.tif','.tiff','.bmp']:
        p = image_dir / f"{image_id}{ext}"
        if p.exists(): return p
    for p in image_dir.iterdir():
        if p.is_file() and p.stem.lower() == image_id.lower() and p.suffix.lower() in IMAGE_EXTS:
            return p
    return None

def build_manifest(dataset_root: Path):
    root = Path(dataset_root) / 'B. Disease Grading'
    train_csv = root/'2. Groundtruths'/'a. IDRiD_Disease Grading_Training Labels.csv'
    test_csv  = root/'2. Groundtruths'/'b. IDRiD_Disease Grading_Testing Labels.csv'
    train_img_dir = root/'1. Original Images'/'a. Training Set'
    test_img_dir  = root/'1. Original Images'/'b. Testing Set'
    for p in [train_csv,test_csv,train_img_dir,test_img_dir]:
        if not p.exists():
            raise FileNotFoundError(f'Missing required dataset path: {p}')

    train_rows = read_label_csv(train_csv)
    test_rows = read_label_csv(test_csv)

    def materialize(rows, img_dir, split):
        out = []
        missing = []
        for r in rows:
            p = find_image(img_dir, r['image_id'])
            if not p:
                missing.append(r['image_id']); continue
            out.append({
                'image_id': r['image_id'],
                'grade': int(r['grade']),
                'split': split,
                'path': str(p.resolve()),
                'filename': p.name,
                'sha256': sha256_file(p),
                'source_csv': r['source_csv'],
            })
        return out, missing

    train_items, missing_train = materialize(train_rows, train_img_dir, 'official_train')
    test_items, missing_test = materialize(test_rows, test_img_dir, 'official_test')
    if missing_train or missing_test:
        raise RuntimeError(f'Missing images. train={missing_train[:5]} test={missing_test[:5]}')
    bad = [x for x in train_items+test_items if x['grade'] not in [0,1,2,3,4]]
    if bad:
        raise RuntimeError(f'Invalid labels found: {bad[:3]}')
    return {
        'train_items': train_items,
        'test_items': test_items,
        'paths': {
            'dataset_root': str(Path(dataset_root).resolve()),
            'train_csv': str(train_csv.resolve()),
            'test_csv': str(test_csv.resolve()),
            'train_img_dir': str(train_img_dir.resolve()),
            'test_img_dir': str(test_img_dir.resolve()),
        }
    }

def audit_and_clean(manifest):
    train_items = list(manifest['train_items'])
    test_items = list(manifest['test_items'])

    # within-train duplicate content groups
    by_hash = defaultdict(list)
    for it in train_items: by_hash[it['sha256']].append(it)
    dup_groups = [v for v in by_hash.values() if len(v)>1]

    removed_train_ids = set()
    dup_actions = []
    for group in dup_groups:
        labels = sorted(set(x['grade'] for x in group))
        ids = [x['image_id'] for x in group]
        if len(labels) == 1:
            # keep canonical lowest image_id
            keep = sorted(group, key=lambda x: x['image_id'])[0]['image_id']
            drop = [x['image_id'] for x in group if x['image_id'] != keep]
            for d in drop: removed_train_ids.add(d)
            dup_actions.append({'type':'within_train_duplicate_same_label','ids':ids,'labels':labels,'kept':keep,'dropped':drop})
        else:
            # conflicting labels - remove all from training (cannot adjudicate clinically)
            for x in group: removed_train_ids.add(x['image_id'])
            dup_actions.append({'type':'within_train_duplicate_conflicting_label','ids':ids,'labels':labels,'kept':None,'dropped':ids})

    # cross-split identical content
    train_hashes = {it['sha256']: it for it in train_items}
    cross = []
    for it in test_items:
        if it['sha256'] in train_hashes:
            other = train_hashes[it['sha256']]
            cross.append({'test_image_id': it['image_id'], 'train_image_id': other['image_id'], 'test_grade': it['grade'], 'train_grade': other['grade'], 'sha256': it['sha256']})
            # preserve official test; remove train duplicate from train pool
            removed_train_ids.add(other['image_id'])

    cleaned_train = [it for it in train_items if it['image_id'] not in removed_train_ids]
    cleaned_test = list(test_items)  # official test preserved

    # sanity: no hash overlap
    tr_hashes = set(x['sha256'] for x in cleaned_train)
    te_hashes = set(x['sha256'] for x in cleaned_test)
    overlap = tr_hashes & te_hashes
    if overlap:
        raise RuntimeError(f'Cross-split content overlap remains after cleaning: {len(overlap)}')

    return cleaned_train, cleaned_test, {
        'duplicate_groups': dup_actions,
        'cross_split_duplicates': cross,
        'removed_train_image_ids': sorted(removed_train_ids),
        'n_train_before': len(train_items),
        'n_train_after': len(cleaned_train),
        'n_test': len(cleaned_test),
    }

def stratified_train_val(items, val_frac=0.15, seed=SEED):
    rng = np.random.RandomState(seed)
    by = defaultdict(list)
    for it in items: by[it['grade']].append(it)
    train, val = [], []
    for g in sorted(by):
        arr = list(by[g])
        rng.shuffle(arr)
        n = len(arr)
        n_val = max(1, int(round(n*val_frac))) if n >= 5 else (1 if n >= 3 else 0)
        if n_val >= n: n_val = max(0, n-1)
        val.extend(arr[:n_val])
        train.extend(arr[n_val:])
    # ensure every class in train has at least 1
    train_ids = set(x['image_id'] for x in train)
    val_ids = set(x['image_id'] for x in val)
    return train, val

class FundusDataset(Dataset):
    def __init__(self, items, input_size=224, train=False):
        self.items = items
        self.input_size = input_size
        self.train = train
    def __len__(self): return len(self.items)
    def __getitem__(self, idx):
        it = self.items[idx]
        img = cv2.imread(it['path'])
        if img is None:
            raise ValueError(f"Cannot read image: {it['path']}")
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img, _ = resize_with_aspect(img, size=self.input_size)
        img = pad_to_square(img, size=self.input_size)
        if self.train:
            if np.random.rand() > 0.5:
                img = np.ascontiguousarray(np.fliplr(img))
            if np.random.rand() > 0.5:
                angle = float(np.random.uniform(-10, 10))
                m = cv2.getRotationMatrix2D((self.input_size/2, self.input_size/2), angle, 1.0)
                img = cv2.warpAffine(img, m, (self.input_size, self.input_size), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            if np.random.rand() > 0.3:
                alpha = float(np.random.uniform(0.9, 1.1))
                beta = float(np.random.uniform(-10, 10))
                img = np.clip(alpha*img + beta, 0, 255).astype(np.uint8)
        img = clahe_equalize(img)
        img = denoise(img, strength=3)
        img = img.astype(np.float32) / 255.0
        mean = np.array([0.485,0.456,0.406], dtype=np.float32)
        std = np.array([0.229,0.224,0.225], dtype=np.float32)
        img = (img - mean) / std
        x = torch.from_numpy(np.ascontiguousarray(img.transpose(2,0,1), dtype=np.float32))
        y = torch.tensor(int(it['grade']), dtype=torch.long)
        return x, y

def compute_metrics(y_true, y_pred, y_prob):
    labels_all = list(range(5))
    cm = confusion_matrix(y_true, y_pred, labels=labels_all)
    report = classification_report(y_true, y_pred, labels=labels_all, target_names=[str(i) for i in labels_all], output_dict=True, zero_division=0)
    per_class = {}
    for c in range(5):
        tp = int(cm[c,c]); fn = int(cm[c,:].sum()-tp); fp=int(cm[:,c].sum()-tp); tn=int(cm.sum()-tp-fn-fp)
        sens = tp/(tp+fn) if (tp+fn)>0 else 0.0
        spec = tn/(tn+fp) if (tn+fp)>0 else 0.0
        prec = tp/(tp+fp) if (tp+fp)>0 else 0.0
        f1 = (2*prec*sens/(prec+sens)) if (prec+sens)>0 else 0.0
        per_class[str(c)] = {'name': CLASS_NAMES[c], 'support': int(cm[c,:].sum()), 'precision': float(prec), 'recall_sensitivity': float(sens), 'specificity': float(spec), 'f1': float(f1), 'tp':tp,'fp':fp,'fn':fn,'tn':tn}
    try:
        roc_auc = float(roc_auc_score(y_true, y_prob, multi_class='ovr', average='macro'))
    except Exception:
        roc_auc = None
    return {
        'accuracy': float(accuracy_score(y_true, y_pred)) if y_true else 0.0,
        'balanced_accuracy': float(recall_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'precision_macro': float(precision_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'recall_macro': float(recall_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'f1_macro': float(f1_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'f1_weighted': float(f1_score(y_true, y_pred, labels=labels_all, average='weighted', zero_division=0)),
        'roc_auc_ovr_macro': roc_auc,
        'confusion_matrix': cm.tolist(),
        'classification_report': report,
        'per_class': per_class,
        'pred_distribution': {str(k): int(sum(1 for p in y_pred if p==k)) for k in range(5)},
        'true_distribution': {str(k): int(sum(1 for t in y_true if t==k)) for k in range(5)},
        'n': int(len(y_true)),
    }

def evaluate(model, loader, device, criterion=None):
    model.eval()
    y_true=[]; y_pred=[]; probs_all=[]; total_loss=0.0; n=0
    with torch.no_grad():
        for x,y in loader:
            x=x.to(device); y=y.to(device)
            logits=model(x)
            if criterion is not None:
                loss=criterion(logits,y); bs=y.size(0); total_loss += float(loss.item())*bs; n+=bs
            prob=torch.softmax(logits,dim=1)
            y_pred += logits.argmax(1).cpu().tolist()
            y_true += y.cpu().tolist()
            probs_all.append(prob.cpu().numpy())
    y_prob = np.concatenate(probs_all, axis=0) if probs_all else np.zeros((0,5),dtype=np.float32)
    m = compute_metrics(y_true, y_pred, y_prob)
    m['loss'] = float(total_loss/max(n,1)) if criterion is not None else None
    return m

def save_json(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding='utf-8')

def plot_curves(history, out_path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    epochs=[h['epoch'] for h in history]
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    axes[0].plot(epochs,[h['train_loss'] for h in history],label='train_loss')
    axes[0].plot(epochs,[h['val_loss'] for h in history],label='val_loss')
    axes[0].set_title('Loss'); axes[0].legend(); axes[0].grid(True,alpha=0.3)
    axes[1].plot(epochs,[h['train_acc'] for h in history],label='train_acc')
    axes[1].plot(epochs,[h['val_acc'] for h in history],label='val_acc')
    axes[1].plot(epochs,[h['val_f1_macro'] for h in history],label='val_f1_macro')
    axes[1].plot(epochs,[h['val_bal_acc'] for h in history],label='val_bal_acc')
    axes[1].set_title('Accuracy / F1 / BalAcc'); axes[1].legend(); axes[1].grid(True,alpha=0.3)
    fig.tight_layout(); fig.savefig(out_path, dpi=160); plt.close(fig)

def plot_confusion(cm, out_path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cm=np.array(cm)
    fig,ax=plt.subplots(figsize=(7,6))
    im=ax.imshow(cm,cmap='Blues')
    ax.set_xticks(range(5)); ax.set_yticks(range(5))
    ax.set_xticklabels(CLASS_NAMES, rotation=30, ha='right')
    ax.set_yticklabels(CLASS_NAMES)
    ax.set_xlabel('Predicted'); ax.set_ylabel('True'); ax.set_title('Confusion Matrix (official untouched test)')
    for i in range(5):
        for j in range(5): ax.text(j,i,str(cm[i,j]),ha='center',va='center')
    fig.colorbar(im,ax=ax,fraction=0.046,pad=0.04)
    fig.tight_layout(); fig.savefig(out_path,dpi=160); plt.close(fig)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset-root', default='../data/datasets/idrid')
    ap.add_argument('--output-dir', default='../data/model/runs/exp1_efficientnet_b0_frozen')
    ap.add_argument('--run-id', default='exp1_efficientnet_b0_frozen')
    ap.add_argument('--epochs', type=int, default=15)
    ap.add_argument('--batch-size', type=int, default=2)
    ap.add_argument('--lr', type=float, default=1e-3)
    ap.add_argument('--weight-decay', type=float, default=1e-4)
    ap.add_argument('--input-size', type=int, default=224)
    ap.add_argument('--val-frac', type=float, default=0.15)
    ap.add_argument('--patience', type=int, default=5)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--num-workers', type=int, default=0)
    ap.add_argument('--cpu', action='store_true')
    ap.add_argument('--pretrained', action='store_true', help='Use ImageNet pretrained weights (requires download/cache)')
    args = ap.parse_args()

    set_seed(args.seed)
    started = time.time(); started_at = datetime.now(timezone.utc).isoformat()
    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Safety: never touch active model
    active_model = Path(Config.MODEL_PATH).resolve()
    if active_model.exists():
        active_before = {'path': str(active_model), 'size': active_model.stat().st_size, 'mtime': active_model.stat().st_mtime, 'sha256': sha256_file(active_model)}
    else:
        active_before = {'path': str(active_model), 'exists': False}

    # Stage A: manifest + audit/cleanup
    manifest = build_manifest(Path(args.dataset_root))
    cleaned_train, cleaned_test, audit = audit_and_clean(manifest)
    # Stratified split on cleaned train only
    train_items, val_items = stratified_train_val(cleaned_train, val_frac=args.val_frac, seed=args.seed)

    # leakage checks
    train_hashes=set(x['sha256'] for x in train_items)
    val_hashes=set(x['sha256'] for x in val_items)
    test_hashes=set(x['sha256'] for x in cleaned_test)
    overlap_tv=train_hashes&val_hashes; overlap_tt=train_hashes&test_hashes; overlap_vt=val_hashes&test_hashes
    if overlap_tv or overlap_tt or overlap_vt:
        raise RuntimeError(f'Leakage after split: train-val={len(overlap_tv)} train-test={len(overlap_tt)} val-test={len(overlap_vt)}')

    def dist(items):
        c=Counter(x['grade'] for x in items); return {str(k):int(c.get(k,0)) for k in range(5)}
    split_manifest = {
        'run_id': args.run_id,
        'created_at': started_at,
        'dataset': manifest['paths'],
        'audit': audit,
        'split_policy': {
            'official_test_preserved': True,
            'val_fraction_of_cleaned_train_pool': args.val_frac,
            'seed': args.seed,
            'stratified': True,
            'dedupe_policy': 'Remove conflicting-label duplicate groups from train; keep lowest-ID for same-label duplicate groups; remove train-side copy of cross-split identical-content duplicate (test preserved).',
        },
        'counts': {'train': len(train_items), 'val': len(val_items), 'test': len(cleaned_test)},
        'distributions': {'train': dist(train_items), 'val': dist(val_items), 'test': dist(cleaned_test)},
        'train_ids': [x['image_id'] for x in train_items],
        'val_ids': [x['image_id'] for x in val_items],
        'test_ids': [x['image_id'] for x in cleaned_test],
        'overlaps_sha256': {'train_val': len(overlap_tv), 'train_test': len(overlap_tt), 'val_test': len(overlap_vt)},
    }
    save_json(out_dir/'split_manifest.json', split_manifest)
    save_json(out_dir/'dataset_audit.json', {'audit': audit, 'paths': manifest['paths'], 'official_counts': {'train': len(manifest['train_items']), 'test': len(manifest['test_items'])}, 'cleaned_counts': {'train': len(cleaned_train), 'test': len(cleaned_test)}})

    print('=== STAGE A ===')
    print('dataset', manifest['paths']['dataset_root'])
    print('official train/test', len(manifest['train_items']), len(manifest['test_items']))
    print('cleaned train/test', len(cleaned_train), len(cleaned_test))
    print('removed_train_ids', audit['removed_train_image_ids'])
    print('cross_split_duplicates', audit['cross_split_duplicates'])
    print('split train/val/test', len(train_items), len(val_items), len(cleaned_test))
    print('train dist', dist(train_items))
    print('val   dist', dist(val_items))
    print('test  dist', dist(cleaned_test))
    print('overlaps', split_manifest['overlaps_sha256'])
    print('active model (must remain unchanged):', active_before)
    sys.stdout.flush()

    # datasets
    ds_train = FundusDataset(train_items, input_size=args.input_size, train=True)
    ds_val = FundusDataset(val_items, input_size=args.input_size, train=False)
    ds_test = FundusDataset(cleaned_test, input_size=args.input_size, train=False)
    device = 'cpu' if args.cpu or not torch.cuda.is_available() else 'cuda'
    pin = False if device=='cpu' else True
    loader_train = DataLoader(ds_train, batch_size=args.batch_size, shuffle=True, num_workers=args.num_workers, pin_memory=pin)
    loader_val = DataLoader(ds_val, batch_size=args.batch_size, shuffle=False, num_workers=args.num_workers, pin_memory=pin)
    loader_test = DataLoader(ds_test, batch_size=args.batch_size, shuffle=False, num_workers=args.num_workers, pin_memory=pin)

    # model
    print('=== STAGE B / EXP1 ===')
    print('loading EfficientNet-B0', 'pretrained' if args.pretrained else 'random-init')
    if args.pretrained:
        weights = models.EfficientNet_B0_Weights.IMAGENET1K_V1
        model = models.efficientnet_b0(weights=weights)
        weights_source = {'name': 'EfficientNet_B0_Weights.IMAGENET1K_V1', 'url': weights.url, 'source':'torchvision', 'license_note':'See torchvision/PyTorch model weights license/terms; ImageNet-pretrained weights.'}
    else:
        model = models.efficientnet_b0(weights=None)
        weights_source = {'name': None, 'url': None, 'source': None}
    # replace head
    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_features, 5)
    # freeze backbone
    for name, p in model.named_parameters():
        p.requires_grad = False
    for p in model.classifier.parameters():
        p.requires_grad = True
    model = model.to(device)

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print('params total/trainable', total_params, trainable_params)
    print('trainable layers:', [n for n,p in model.named_parameters() if p.requires_grad])

    # class weights
    counts = np.array([max(1,sum(1 for x in train_items if x['grade']==i)) for i in range(5)], dtype=np.float64)
    class_weights = torch.tensor((len(train_items) / (5.0*counts)), dtype=torch.float32).to(device)
    print('class_weights', class_weights.detach().cpu().tolist())
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=args.weight_decay)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='max', factor=0.5, patience=2)

    config = {
        'run_id': args.run_id,
        'experiment': 'Exp1 EfficientNet-B0 frozen classifier head',
        'seed': args.seed,
        'input_size': args.input_size,
        'batch_size': args.batch_size,
        'epochs': args.epochs,
        'lr': args.lr,
        'weight_decay': args.weight_decay,
        'optimizer': 'AdamW',
        'scheduler': 'ReduceLROnPlateau(monitor=val_f1_macro,factor=0.5,patience=2)',
        'loss': 'CrossEntropyLoss(class_weighted)',
        'patience': args.patience,
        'device': device,
        'num_workers': args.num_workers,
        'pretrained': args.pretrained,
        'weights_source': weights_source,
        'model': 'torchvision.efficientnet_b0',
        'frozen_backbone': True,
        'trainable_params': trainable_params,
        'total_params': total_params,
        'augmentation': 'hflip, rotation<=10deg, mild brightness/contrast, CLAHE, denoise (train only)',
        'preprocessing': 'resize_with_aspect+pad_to_square+CLAHE+denoise+ImageNet norm (same deterministic family)',
    }
    save_json(out_dir/'run_config.json', config)

    history=[]; best_score=-1.0; best_epoch=0; no_improve=0
    best_path = out_dir/'checkpoint_best.pth'
    last_path = out_dir/'checkpoint_last.pth'
    log_lines=[]

    def log(msg):
        line=f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"; print(line, flush=True); log_lines.append(line)

    log(f"Starting. device={device} train={len(train_items)} val={len(val_items)} test={len(cleaned_test)} trainable={trainable_params}/{total_params}")
    log(f"RAM start: {ram_snapshot()}")

    for epoch in range(1, args.epochs+1):
        ep_start=time.time(); model.train(); total_loss=0.0; n=0; correct=0
        for bi,(x,y) in enumerate(loader_train,1):
            x=x.to(device); y=y.to(device)
            optimizer.zero_grad()
            logits=model(x)
            loss=criterion(logits,y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            bs=y.size(0); total_loss += float(loss.item())*bs; n+=bs; correct += int((logits.argmax(1)==y).sum().item())
            if bi % 20 == 0 or bi == len(loader_train):
                log(f"epoch {epoch}/{args.epochs} batch {bi}/{len(loader_train)} loss={total_loss/max(n,1):.4f} acc={correct/max(n,1):.4f} rss_mb={ram_snapshot().get('process_rss_mb')}")
        train_loss=total_loss/max(n,1); train_acc=correct/max(n,1)
        val_m = evaluate(model, loader_val, device, criterion)
        scheduler.step(val_m['f1_macro'])
        row = {'epoch':epoch,'train_loss':float(train_loss),'train_acc':float(train_acc),'val_loss':val_m['loss'],'val_acc':val_m['accuracy'],'val_bal_acc':val_m['balanced_accuracy'],'val_f1_macro':val_m['f1_macro'],'val_precision_macro':val_m['precision_macro'],'val_recall_macro':val_m['recall_macro'],'val_auc_ovr':val_m['roc_auc_ovr_macro'],'lr':float(optimizer.param_groups[0]['lr']),'epoch_seconds':round(time.time()-ep_start,2),'rss_mb':ram_snapshot().get('process_rss_mb')}
        history.append(row)
        log(f"epoch {epoch} done train_loss={train_loss:.4f} train_acc={train_acc:.4f} val_loss={val_m['loss']:.4f} val_acc={val_m['accuracy']:.4f} val_bal_acc={val_m['balanced_accuracy']:.4f} val_f1={val_m['f1_macro']:.4f} lr={row['lr']:.6g} time={row['epoch_seconds']:.1f}s")

        score=float(val_m['f1_macro'])
        if score > best_score:
            best_score=score; best_epoch=epoch; no_improve=0
            torch.save({'state_dict':model.state_dict(),'model_name':'efficientnet_b0','num_classes':5,'input_size':args.input_size,'class_names':CLASS_NAMES,'seed':args.seed,'best_epoch':best_epoch,'best_val_f1_macro':best_score,'run_id':args.run_id,'pretrained':args.pretrained,'weights_source':weights_source,'frozen_backbone':True}, best_path)
            log(f"  saved BEST {best_path}")
        else:
            no_improve += 1
            log(f"  no improvement ({no_improve}/{args.patience})")
        torch.save({'epoch':epoch,'model_state_dict':model.state_dict(),'optimizer_state_dict':optimizer.state_dict(),'scheduler_state_dict':scheduler.state_dict(),'best_score':best_score,'best_epoch':best_epoch,'epochs_no_improve':no_improve,'history':history,'config':config}, last_path)
        save_json(out_dir/'training_history.json', history)
        (out_dir/'training_log.txt').write_text('\n'.join(log_lines)+'\n', encoding='utf-8')
        if no_improve >= args.patience:
            log(f"Early stopping at epoch {epoch} (best epoch {best_epoch}, best val_f1_macro={best_score:.4f})")
            break

    # evaluate best on untouched test
    best_payload = torch.load(best_path, map_location=device, weights_only=True)
    best_model = models.efficientnet_b0(weights=None)
    best_model.classifier[1] = nn.Linear(best_model.classifier[1].in_features, 5)
    best_model.load_state_dict(best_payload['state_dict'])
    best_model = best_model.to(device).eval()
    val_best = evaluate(best_model, loader_val, device, criterion)
    test_m = evaluate(best_model, loader_test, device, criterion)

    plot_curves(history, out_dir/'training_history.png')
    plot_confusion(test_m['confusion_matrix'], out_dir/'confusion_matrix.png')
    save_json(out_dir/'classification_report.json', test_m['classification_report'])
    save_json(out_dir/'per_class_metrics.json', test_m['per_class'])
    save_json(out_dir/'val_metrics_best.json', val_best)
    save_json(out_dir/'test_metrics_untouched.json', test_m)

    finished = datetime.now(timezone.utc).isoformat()
    active_after = {'path': str(active_model), 'size': active_model.stat().st_size, 'mtime': active_model.stat().st_mtime, 'sha256': sha256_file(active_model)} if active_model.exists() else {'path':str(active_model),'exists':False}

    summary = {
        'run_id': args.run_id, 'started_at': started_at, 'finished_at': finished,
        'duration_seconds': round(time.time()-started,2),
        'config': config,
        'dataset': split_manifest['counts'] | {'distributions': split_manifest['distributions'], 'overlaps_sha256': split_manifest['overlaps_sha256']},
        'selection': {'best_epoch':best_epoch,'best_val_f1_macro':best_score,'epochs_ran':len(history),'early_stopped': no_improve>=args.patience},
        'val_metrics_best': val_best,
        'test_metrics_untouched': test_m,
        'active_model_before': active_before,
        'active_model_after': active_after,
        'active_model_unchanged': active_before.get('sha256') == active_after.get('sha256'),
        'artifacts': {p.name: str((out_dir/p.name).resolve()) for p in [
            'split_manifest.json','dataset_audit.json','run_config.json','training_history.json','training_history.png','confusion_matrix.png','classification_report.json','per_class_metrics.json','val_metrics_best.json','test_metrics_untouched.json','checkpoint_best.pth','checkpoint_last.pth','training_log.txt','model_metadata.json']},
    }
    save_json(out_dir/'model_metadata.json', summary)
    save_json(out_dir/'metrics.json', summary)
    (out_dir/'training_log.txt').write_text('\n'.join(log_lines)+'\n', encoding='utf-8')

    log('DONE')
    log(f"best_epoch={best_epoch} best_val_f1_macro={best_score:.4f}")
    log(f"TEST accuracy={test_m['accuracy']:.4f} bal_acc={test_m['balanced_accuracy']:.4f} macro_f1={test_m['f1_macro']:.4f} weighted_f1={test_m['f1_weighted']:.4f} auc={test_m['roc_auc_ovr_macro']}")
    log(f"TEST per_class recall: " + ', '.join([f"{k}:{v['recall_sensitivity']:.3f}(n={v['support']})" for k,v in test_m['per_class'].items()]))
    log(f"active_model_unchanged={summary['active_model_unchanged']}")
    return 0

if __name__ == '__main__':
    # cv2 import delayed (used in Dataset)
    import cv2
    raise SystemExit(main())
