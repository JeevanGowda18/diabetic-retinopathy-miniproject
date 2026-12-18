import json, os, random, time, platform, sys
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from sklearn.metrics import confusion_matrix, classification_report, roc_auc_score, accuracy_score, precision_score, recall_score, f1_score

from app.ai.model import build_model
from app.scripts.train_model import parse_idrid_splits, stratified_split, FundusDataset
from app.config import Config

# ---------------- CONFIG (CPU-safe for 8GB RAM) ----------------
SEED = 42
INPUT_SIZE = 224
BATCH_SIZE = 4
EPOCHS = 25
LR = 1e-3
WEIGHT_DECAY = 1e-4
VAL_FRAC = 0.15  # of official train pool only
PATIENCE = 7
NUM_WORKERS = 0
DEVICE = 'cpu'
MODEL_ARCH = Config.MODEL_ARCH
NUM_CLASSES = 5
CLASS_NAMES = ['No DR', 'Mild NPDR', 'Moderate NPDR', 'Severe NPDR', 'Proliferative DR']

root = Path('../data/datasets/idrid')
run_id = datetime.now().strftime('baseline_cnn_%Y%m%d_%H%M%S')
out_dir = Path('../data/model/runs') / run_id
out_dir.mkdir(parents=True, exist_ok=True)
active_ckpt = Path(Config.MODEL_PATH)  # must NOT be overwritten

# ---------------- RAM monitor ----------------
try:
    import psutil
    proc = psutil.Process(os.getpid())
    def ram_mb():
        return proc.memory_info().rss / (1024*1024)
    def sys_ram():
        vm = psutil.virtual_memory()
        return {'total_mb': round(vm.total/(1024*1024),1), 'available_mb': round(vm.available/(1024*1024),1), 'used_mb': round(vm.used/(1024*1024),1), 'percent': vm.percent}
except Exception as e:
    def ram_mb():
        return None
    def sys_ram():
        return {'error': str(e)}

ram_samples = []

def sample_ram(label):
    s = {'label': label, 'time': time.time(), 'process_rss_mb': ram_mb(), 'system': sys_ram()}
    ram_samples.append(s)
    return s

# ---------------- reproducibility ----------------
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)
torch.use_deterministic_algorithms(False)

sample_ram('start')

# ---------------- data (leakage-safe) ----------------
train_pool, test_items = parse_idrid_splits(root)
if not test_items:
    raise RuntimeError('Official test split not found; refusing to auto-create test split for this run.')
train_items, val_items, _ = stratified_split(train_pool, test_frac=0.0, val_frac=VAL_FRAC, seed=SEED)
# hard checks
train_paths=set(p for p,_ in train_items)
val_paths=set(p for p,_ in val_items)
test_paths=set(p for p,_ in test_items)
assert train_paths.isdisjoint(val_paths)
assert train_paths.isdisjoint(test_paths)
assert val_paths.isdisjoint(test_paths)

from collections import Counter

def dist(items):
    c = Counter(g for _,g in items)
    return {str(k): int(c.get(k,0)) for k in range(5)}

print('RUN_ID', run_id)
print('OUT_DIR', str(out_dir.resolve()))
print('ACTIVE_CKPT (will NOT overwrite)', str(active_ckpt.resolve()))
print('train/val/test sizes', len(train_items), len(val_items), len(test_items))
print('train dist', dist(train_items))
print('val dist', dist(val_items))
print('test dist', dist(test_items))
print('overlaps', len(train_paths&val_paths), len(train_paths&test_paths), len(val_paths&test_paths))

# ---------------- datasets/loaders ----------------
train_ds = FundusDataset(train_items, input_size=INPUT_SIZE, train=True)
val_ds = FundusDataset(val_items, input_size=INPUT_SIZE, train=False)
test_ds = FundusDataset(test_items, input_size=INPUT_SIZE, train=False)
train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, num_workers=NUM_WORKERS)
val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=NUM_WORKERS)
test_loader = DataLoader(test_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=NUM_WORKERS)
sample_ram('after_data_loaders')

# ---------------- model ----------------
model = build_model(num_classes=NUM_CLASSES, device=DEVICE)
params_total = sum(p.numel() for p in model.parameters())
params_trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
print('params_total', params_total, 'params_trainable', params_trainable)

labels=[g for _,g in train_items]
counts=np.bincount(labels, minlength=5)
class_weights = (len(labels) / (5 * np.maximum(counts,1))).astype(np.float32)
class_weights_t=torch.tensor(class_weights)
print('class_weights', class_weights.tolist())

criterion = nn.CrossEntropyLoss(weight=class_weights_t)
optimizer = optim.AdamW(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='max', factor=0.5, patience=2)

# ---------------- resume ----------------
ckpt_last = out_dir / 'checkpoint_last.pth'
ckpt_best = out_dir / 'checkpoint_best.pth'
start_epoch = 1
best_score = -1.0
best_epoch = 0
epochs_no_improve = 0
history = []

if ckpt_last.exists():
    print('RESUMING from', ckpt_last)
    payload = torch.load(ckpt_last, map_location='cpu', weights_only=True)
    model.load_state_dict(payload['model_state_dict'])
    optimizer.load_state_dict(payload['optimizer_state_dict'])
    if payload.get('scheduler_state_dict'):
        scheduler.load_state_dict(payload['scheduler_state_dict'])
    start_epoch = int(payload.get('epoch', 0)) + 1
    best_score = float(payload.get('best_score', -1.0))
    best_epoch = int(payload.get('best_epoch', 0))
    epochs_no_improve = int(payload.get('epochs_no_improve', 0))
    history = payload.get('history', [])
    print('resumed start_epoch', start_epoch, 'best_score', best_score, 'best_epoch', best_epoch)

# ---------------- helpers ----------------

def eval_model(model, loader, device):
    model.eval()
    y_true, y_pred, y_prob = [], [], []
    total_loss=0.0; n=0
    with torch.no_grad():
        for x, y in loader:
            x=x.to(device); y=y.to(device)
            logits = model(x)
            loss = criterion(logits, y)
            bs=y.size(0)
            total_loss += loss.item()*bs; n+=bs
            probs = torch.softmax(logits, dim=1)
            y_pred += logits.argmax(1).cpu().tolist()
            y_true += y.cpu().tolist()
            y_prob.append(probs.cpu().numpy())
    y_prob = np.concatenate(y_prob, axis=0) if y_prob else np.zeros((0,5))
    labels_all=list(range(5))
    cm = confusion_matrix(y_true, y_pred, labels=labels_all)
    report = classification_report(y_true, y_pred, labels=labels_all, target_names=[str(i) for i in labels_all], output_dict=True, zero_division=0)
    per_class = {}
    for i in range(5):
        tp = cm[i,i]
        fn = cm[i,:].sum() - tp
        fp = cm[:,i].sum() - tp
        tn = cm.sum() - tp - fn - fp
        sens = tp/(tp+fn) if (tp+fn)>0 else 0.0
        spec = tn/(tn+fp) if (tn+fp)>0 else 0.0
        prec = tp/(tp+fp) if (tp+fp)>0 else 0.0
        f1 = (2*prec*sens/(prec+sens)) if (prec+sens)>0 else 0.0
        per_class[str(i)] = {
            'name': CLASS_NAMES[i],
            'support': int(cm[i,:].sum()),
            'sensitivity_recall': float(sens),
            'specificity': float(spec),
            'precision': float(prec),
            'f1': float(f1),
        }
    try:
        roc_auc = float(roc_auc_score(y_true, y_prob, multi_class='ovr', average='macro'))
    except Exception:
        roc_auc = None
    pred_dist = {str(k): int(sum(1 for p in y_pred if p==k)) for k in range(5)}
    true_dist = {str(k): int(sum(1 for t in y_true if t==k)) for k in range(5)}
    metrics = {
        'loss': float(total_loss/max(n,1)),
        'accuracy': float(accuracy_score(y_true, y_pred)) if n else 0.0,
        'balanced_accuracy': float(recall_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'precision_macro': float(precision_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'recall_macro': float(recall_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'f1_macro': float(f1_score(y_true, y_pred, labels=labels_all, average='macro', zero_division=0)),
        'roc_auc_ovr_macro': roc_auc,
        'confusion_matrix': cm.tolist(),
        'classification_report': report,
        'per_class': per_class,
        'pred_distribution': pred_dist,
        'true_distribution': true_dist,
        'n': int(n),
    }
    return metrics, y_true, y_pred

# ---------------- training loop ----------------
train_start = time.time()
log_lines = []
def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    line=f'[{ts}] {msg}'
    print(line, flush=True)
    log_lines.append(line)

log(f'Starting training run {run_id}')
log(f'Config: epochs={EPOCHS} batch={BATCH_SIZE} input={INPUT_SIZE} lr={LR} wd={WEIGHT_DECAY} patience={PATIENCE} device={DEVICE} seed={SEED} workers={NUM_WORKERS}')
log(f'System RAM at start: {sys_ram()}')

for epoch in range(start_epoch, EPOCHS+1):
    epoch_start=time.time()
    model.train()
    total_loss=0.0; n=0; correct=0
    for batch_i,(imgs,y) in enumerate(train_loader,1):
        imgs=imgs.to(DEVICE); y=y.to(DEVICE)
        optimizer.zero_grad()
        logits=model(imgs)
        loss=criterion(logits,y)
        loss.backward()
        optimizer.step()
        bs=y.size(0)
        total_loss += loss.item()*bs; n+=bs
        correct += (logits.argmax(1)==y).sum().item()
        if batch_i % 20 == 0 or batch_i==len(train_loader):
            rss = ram_mb()
            rss_s = f'{rss:.1f}MB' if rss is not None else 'n/a'
            log(f'epoch {epoch}/{EPOCHS} batch {batch_i}/{len(train_loader)} train_loss={total_loss/n:.4f} train_acc={correct/n:.4f} rss={rss_s}')
    train_loss = total_loss/max(n,1)
    train_acc = correct/max(n,1)

    val_metrics, _, _ = eval_model(model, val_loader, DEVICE)
    scheduler.step(val_metrics['f1_macro'])
    epoch_time = time.time()-epoch_start
    sample_ram(f'epoch_{epoch}_end')

    row = {
        'epoch': epoch,
        'train_loss': float(train_loss),
        'train_acc': float(train_acc),
        'val_loss': val_metrics['loss'],
        'val_accuracy': val_metrics['accuracy'],
        'val_balanced_accuracy': val_metrics['balanced_accuracy'],
        'val_f1_macro': val_metrics['f1_macro'],
        'val_precision_macro': val_metrics['precision_macro'],
        'val_recall_macro': val_metrics['recall_macro'],
        'val_roc_auc_ovr_macro': val_metrics['roc_auc_ovr_macro'],
        'lr': float(optimizer.param_groups[0]['lr']),
        'epoch_seconds': round(epoch_time,2),
        'process_rss_mb': ram_mb(),
    }
    history.append(row)
    log(f"epoch {epoch} done train_loss={train_loss:.4f} train_acc={train_acc:.4f} val_loss={val_metrics['loss']:.4f} val_acc={val_metrics['accuracy']:.4f} val_f1_macro={val_metrics['f1_macro']:.4f} val_bal_acc={val_metrics['balanced_accuracy']:.4f} lr={row['lr']:.6g} time={epoch_time:.1f}s")

    score = val_metrics['f1_macro']
    improved = score > best_score
    if improved:
        best_score = score
        best_epoch = epoch
        epochs_no_improve = 0
        torch.save({
            'state_dict': model.state_dict(),
            'model_arch': MODEL_ARCH,
            'num_classes': NUM_CLASSES,
            'input_size': INPUT_SIZE,
            'class_names': CLASS_NAMES,
            'seed': SEED,
            'best_epoch': best_epoch,
            'best_val_f1_macro': best_score,
            'note': 'Best-by-validation-macro-F1 checkpoint. Not auto-activated.',
        }, ckpt_best)
        log(f'  saved BEST checkpoint (val_f1_macro={best_score:.4f})')
    else:
        epochs_no_improve += 1
        log(f'  no improvement ({epochs_no_improve}/{PATIENCE})')

    torch.save({
        'epoch': epoch,
        'model_state_dict': model.state_dict(),
        'optimizer_state_dict': optimizer.state_dict(),
        'scheduler_state_dict': scheduler.state_dict(),
        'best_score': best_score,
        'best_epoch': best_epoch,
        'epochs_no_improve': epochs_no_improve,
        'history': history,
        'config': {
            'seed': SEED,'input_size':INPUT_SIZE,'batch_size':BATCH_SIZE,'epochs_max':EPOCHS,'lr':LR,'weight_decay':WEIGHT_DECAY,
            'val_frac':VAL_FRAC,'patience':PATIENCE,'num_workers':NUM_WORKERS,'device':DEVICE,'model_arch':MODEL_ARCH
        }
    }, ckpt_last)

    (out_dir/'training_history.json').write_text(json.dumps(history, indent=2), encoding='utf-8')

    if epochs_no_improve >= PATIENCE:
        log(f'Early stopping at epoch {epoch} (best epoch {best_epoch}, best val_f1_macro {best_score:.4f})')
        break

train_end = time.time()
training_seconds = train_end - train_start
sample_ram('training_end')

# ---------------- final evaluation on UNTOUCHED official test (once) ----------------
log('Loading best checkpoint for final test evaluation (official test set, untouched)...')
best_payload = torch.load(ckpt_best, map_location='cpu', weights_only=True)
best_model = build_model(num_classes=NUM_CLASSES, device=DEVICE)
best_model.load_state_dict(best_payload['state_dict'])
best_model.eval()
test_metrics, y_true, y_pred = eval_model(best_model, test_loader, DEVICE)
val_best_metrics, _, _ = eval_model(best_model, val_loader, DEVICE)
sample_ram('after_test_eval')

# ---------------- artifacts ----------------
(out_dir/'classification_report.json').write_text(json.dumps(test_metrics['classification_report'], indent=2), encoding='utf-8')
(out_dir/'per_class_metrics.json').write_text(json.dumps(test_metrics['per_class'], indent=2), encoding='utf-8')

cm = np.array(test_metrics['confusion_matrix'])
fig, ax = plt.subplots(figsize=(7,6))
im = ax.imshow(cm, cmap='Blues')
ax.set_xticks(range(5)); ax.set_yticks(range(5))
ax.set_xticklabels(CLASS_NAMES, rotation=30, ha='right')
ax.set_yticklabels(CLASS_NAMES)
ax.set_xlabel('Predicted'); ax.set_ylabel('True')
ax.set_title('Confusion Matrix (Official Test Set, Untouched)')
for i in range(5):
    for j in range(5):
        ax.text(j,i,str(cm[i,j]), ha='center', va='center', color='black')
fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
fig.tight_layout()
fig.savefig(out_dir/'confusion_matrix.png', dpi=160)
plt.close(fig)

epochs_ran = [h['epoch'] for h in history]
fig, axes = plt.subplots(1,2, figsize=(11,4))
axes[0].plot(epochs_ran, [h['train_loss'] for h in history], label='train_loss')
axes[0].plot(epochs_ran, [h['val_loss'] for h in history], label='val_loss')
axes[0].set_title('Loss'); axes[0].set_xlabel('Epoch'); axes[0].legend(); axes[0].grid(True, alpha=0.3)
axes[1].plot(epochs_ran, [h['train_acc'] for h in history], label='train_acc')
axes[1].plot(epochs_ran, [h['val_accuracy'] for h in history], label='val_acc')
axes[1].plot(epochs_ran, [h['val_f1_macro'] for h in history], label='val_f1_macro')
axes[1].set_title('Accuracy / F1'); axes[1].set_xlabel('Epoch'); axes[1].legend(); axes[1].grid(True, alpha=0.3)
fig.tight_layout()
fig.savefig(out_dir/'training_history.png', dpi=160)
plt.close(fig)

# also save metrics summary
metrics_payload = {
    'run_id': run_id,
    'created_at': datetime.now(timezone.utc).isoformat(),
    'dataset': {'name':'IDRiD Disease Grading','train':len(train_items),'val':len(val_items),'test':len(test_items),'test_untouched':True},
    'model': {'arch': MODEL_ARCH, 'params_total': params_total},
    'config': {'seed':SEED,'input_size':INPUT_SIZE,'batch_size':BATCH_SIZE,'lr':LR,'weight_decay':WEIGHT_DECAY,'patience':PATIENCE,'epochs_max':EPOCHS},
    'selection': {'best_epoch':best_epoch,'best_val_f1_macro':best_score},
    'final_test_official_untouched': {k:v for k,v in test_metrics.items() if k!='classification_report'},
    'final_val_best_ckpt': {k:v for k,v in val_best_metrics.items() if k!='classification_report'},
}
(out_dir/'metrics.json').write_text(json.dumps(metrics_payload, indent=2), encoding='utf-8')

meta = {
    **metrics_payload,
    'hardware': {
        'platform': platform.platform(),
        'processor': platform.processor(),
        'python': sys.version,
        'torch': torch.__version__,
        'cuda_available': torch.cuda.is_available(),
        'device_used': DEVICE,
        'system_ram_start': sys_ram(),
    },
    'dataset_distribution': {
        'train': dist(train_items),
        'val': dist(val_items),
        'test': dist(test_items),
    },
    'overlaps': {
        'train_val': len(train_paths&val_paths),
        'train_test': len(train_paths&test_paths),
        'val_test': len(val_paths&test_paths),
    },
    'training': {
        'epochs_ran': len(history),
        'best_epoch': best_epoch,
        'best_val_f1_macro': best_score,
        'training_seconds': round(training_seconds,2),
        'training_minutes': round(training_seconds/60,2),
        'early_stopped': epochs_no_improve >= PATIENCE,
    },
    'artifacts': {
        'checkpoint_best': str(ckpt_best.resolve()),
        'checkpoint_last': str(ckpt_last.resolve()),
        'metrics': str((out_dir/'metrics.json').resolve()),
        'classification_report': str((out_dir/'classification_report.json').resolve()),
        'per_class_metrics': str((out_dir/'per_class_metrics.json').resolve()),
        'confusion_matrix_png': str((out_dir/'confusion_matrix.png').resolve()),
        'training_history_png': str((out_dir/'training_history.png').resolve()),
        'training_history_json': str((out_dir/'training_history.json').resolve()),
        'training_log': str((out_dir/'training_log.txt').resolve()),
        'ram_samples': str((out_dir/'ram_samples.json').resolve()),
    },
    'safety': {
        'active_model_not_modified': True,
        'active_model_path': str(active_ckpt.resolve()),
        'active_model_size_after': active_ckpt.stat().st_size,
        'active_model_mtime_after': os.path.getmtime(active_ckpt),
        'note': 'New checkpoint saved only under runs/. Not activated.',
    },
    'limitations': [
        'Small dataset (IDRiD): 413 train-pool / 103 official test; class imbalance (Mild/Proliferative scarce).',
        '1 split, no external validation; results are unstable and not clinical evidence.',
        'CPU-only training on 8GB RAM laptop; lightweight baseline CNN (not pretrained).',
        'Do not use for autonomous diagnosis.',
    ],
}
(out_dir/'model_metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
(out_dir/'training_log.txt').write_text('\n'.join(log_lines), encoding='utf-8')
(out_dir/'ram_samples.json').write_text(json.dumps(ram_samples, indent=2), encoding='utf-8')

print('===DONE===')
print('training_seconds', round(training_seconds,2))
print('epochs_ran', len(history))
print('best_epoch', best_epoch, 'best_val_f1_macro', best_score)
print('TEST accuracy', test_metrics['accuracy'])
print('TEST balanced_accuracy', test_metrics['balanced_accuracy'])
print('TEST macro_f1', test_metrics['f1_macro'])
print('TEST macro_recall', test_metrics['recall_macro'])
print('TEST macro_precision', test_metrics['precision_macro'])
print('TEST roc_auc', test_metrics['roc_auc_ovr_macro'])
print('TEST confusion', test_metrics['confusion_matrix'])
print('TEST per_class', json.dumps(test_metrics['per_class']))
print('ACTIVE_CKPT_SIZE_AFTER', active_ckpt.stat().st_size)
print('ACTIVE_CKPT_MTIME_AFTER', os.path.getmtime(active_ckpt))
print('ARTIFACTS', str(out_dir.resolve()))
