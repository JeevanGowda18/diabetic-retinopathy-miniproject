# Model, dataset and explainability

## 1. Dataset provenance

**IDRiD — Indian Diabetic Retinopathy Image Dataset** (Disease Grading subset).

- Source: Zenodo record **17219542**
- Archive: `B. Disease Grading.zip` (212,405,123 bytes)
- Download URL used by `app/scripts/train_model.py`:
  `https://zenodo.org/api/records/17219542/files/B.%20Disease%20Grading.zip/content`
- Licence/terms: follow the IDRiD publication and Zenodo record. The dataset is
  for research; it is **not** a substitute for local clinical validation.

The extracted layout is:

```
data/datasets/idrid/
  B. Disease Grading/
    1. Original Images/
      a. Training Set/   (413 JPGs)
      b. Testing Set/    (103 JPGs)
    2. Groundtruths/
      a. IDRiD_Disease Grading_Training Labels.csv
      b. IDRiD_Disease Grading_Testing Labels.csv
```

The label column is `Retinopathy grade` and the image id column is
`Image name`. Grades map to the five classes:

| Grade | Class |
| --- | --- |
| 0 | No DR |
| 1 | Mild NPDR |
| 2 | Moderate NPDR |
| 3 | Severe NPDR |
| 4 | Proliferative DR |

### Official split used

The training script respects IDRiD's official split: the 413 training images
are split into **347 train / 61 validation**, and the 103 official test images
are kept completely unseen for the final evaluation.

Observed distributions:

| Split | 0 | 1 | 2 | 3 | 4 | Total |
| --- | --- | --- | --- | --- | --- | --- |
| Train | 113 | 16 | 115 | 62 | 41 | 347 |
| Validation | — | — | — | — | — | 61 |
| Test | 34 | 5 | 32 | 19 | 13 | 103 |

The class imbalance (especially grade 1: 16 train / 5 test images) is the main
reason macro-F1 is much lower than accuracy.

---

## 2. Preprocessing

Identical code is used for training and inference (`app/ai/preprocessing.py`):
1. Read with OpenCV, convert BGR → RGB.
2. Aspect-preserving resize to fit `384 × 384`, then pad to a square.
3. CLAHE on the luminance channel (local contrast).
4. Mild denoise.
5. Scale to `[0, 1]`, ImageNet mean/std normalization.
6. CHW tensor, batch dimension added at inference.

Training adds only mild augmentation: horizontal flip (50%) and small
rotations (±3°). No synthetic images, no test-time leakage.

### Image-quality gate

`assess_image_quality` measures Laplacian variance (sharpness), grayscale
standard deviation (illumination) and channel brightness on the 384 px image:

| Status | Sharpness | Illumination | Brightness |
| --- | --- | --- | --- |
| `good` | > 30 | > 15 | > 25 |
| `needs_review` | > 7 | > 6 | > 10 |
| `ungradable` | otherwise | | |

The thresholds are calibrated on retinal images, which are naturally smoother
than ordinary photographs. `needs_review`/`ungradable` is shown to the user as a
quality warning; it is never hidden, and it never changes the model output.

---

## 3. Architecture

`DRVisionAICNN` (`app/ai/model.py`), ~2.5 M parameters:

```
ConvBlock(3 → 32, stride 2)  → MaxPool
ConvBlock(32 → 48, stride 2) → MaxPool
ConvBlock(48 → 64, stride 2) → MaxPool
ConvBlock(64 → 80, stride 2) → AdaptiveAvgPool(2×2)
Flatten(80×4) → Dropout(0.4) → Linear(320 → 5)
```

Each `ConvBlock` is `Conv3×3 → BatchNorm → ReLU → Conv3×3 → BatchNorm → ReLU`.
The final `AdaptiveAvgPool(2×2)` keeps a spatial map so Grad-CAM has a real
feature grid (2×2 at the last block, upsampled for display).

- Checkpoint: `data/model/dr_vision_ai_model.pth` (raw `state_dict`)
- Version string: `dr-lightweight-cnn-v1`
- Device: CPU by default (`DEVICE=cpu`); CUDA is used automatically if available
  and requested.

---

## 4. Training configuration

| Setting | Value |
| --- | --- |
| Loss | CrossEntropyLoss, class weights, label smoothing 0.05 |
| Class weights | `[0.784, 2.083, 0.777, 1.058, 1.301]` (sqrt-inverse frequency) |
| Optimizer | AdamW, lr `1e-3`, weight decay `1e-4` |
| Schedule | Cosine annealing to `1e-6` |
| Batch size | 16 |
| Epochs | 8 |
| Seed | 1337 |
| Input | 384 × 384 |

Class weights are computed only from the training split. The best checkpoint is
selected by validation accuracy, then evaluated once on the official test set.

Reproduce:

```powershell
Set-Location backend
python -m app.scripts.train_model --dataset-root ..\data\datasets\idrid --epochs 8 --batch-size 16
```

Outputs `data/model/dr_vision_ai_model.pth`, `data/model/metrics.json` and a
training log.

---

## 5. Held-out results (current checkpoint)

Evaluated on the 103 official test images:

| Metric | Value |
| --- | --- |
| Accuracy | **0.3107** |
| Macro precision | 0.2433 |
| Macro recall | 0.2436 |
| Macro F1 | **0.2367** |
| Macro ROC-AUC (OvR) | **0.6129** |

Per class:

| Class | Precision | Recall | F1 | Support |
| --- | --- | --- | --- | --- |
| No DR | 0.478 | 0.324 | 0.386 | 34 |
| Mild NPDR | 0.000 | 0.000 | 0.000 | 5 |
| Moderate NPDR | 0.306 | 0.344 | 0.324 | 32 |
| Severe NPDR | 0.321 | 0.474 | 0.383 | 19 |
| Proliferative DR | 0.111 | 0.077 | 0.091 | 13 |

Confusion matrix (rows = true, columns = predicted):

```
[[11,  3, 12,  8,  0],
 [ 1,  0,  2,  2,  0],
 [ 6,  4, 11,  6,  5],
 [ 2,  0,  5,  9,  3],
 [ 3,  0,  6,  3,  1]]
```

### Honest interpretation

These numbers are **not** clinically adequate. They reflect:

- a very small training set (347 images) for five fine-grained grades,
- severe class imbalance (only 16 mild images in training),
- a lightweight from-scratch CNN trained for only 8 epochs on CPU,
- genuine domain difficulty: IDRiD grading is subtle even for experts.

The model is useful as an end-to-end demonstration of a real, explainable
screening pipeline — not as a diagnostic device. Improvements that would
plausibly help: pretrained ImageNet backbone, stronger augmentation, longer
training, ordinal loss / grade-aware objectives, lesion segmentation features,
and external multi-site validation. See `docs/LIMITATIONS.md`.

The app always reports the model's real probabilities. It never fabricates a
prediction or a heatmap. If the checkpoint is missing or inference fails, the
API returns an explicit error (`MODEL_UNAVAILABLE` / `SCREENING_FAILED`).

---

## 6. Grad-CAM (genuine explainability)

Implementation: `app/ai/gradcam.py`.

1. Register a forward hook on the last `Conv2d` of the final `ConvBlock`
   (`Conv2d(80 → 80)`), before global pooling.
2. Forward the preprocessed image with gradients enabled.
3. Backpropagate the logit of the **predicted class**.
4. Global-average-pool the gradients to obtain per-channel weights.
5. Weighted sum of the activation maps, ReLU, normalize to `[0, 1]`.
6. Map the CAM back through the same aspect-preserving letterbox used for
   inference, so the heatmap lines up with the actual photograph.
7. Upsample the content region to the display image (long side ≤ 1024 px),
   apply the `hot` colormap, and blur slightly.
8. Overlay on the original fundus image (`0.5 × original + 0.6 × heatmap`).

Two PNGs are written per screening:

- `data/gradcam/DRV-G…_heatmap.png` — raw attention map
- `data/gradcam/DRV-G…_overlay.png` — image + attention

Both are served only through authenticated `/static/gradcam/...` routes.
If Grad-CAM fails, the failure is recorded in `Prediction.gradcam_error` and
the UI says the heatmap is unavailable; no placeholder image is generated.

**What Grad-CAM means here:** it shows which regions influenced the model's
score. It is not lesion detection, segmentation, or proof that a lesion exists.
A bright region can reflect normal anatomy, image artifact, or a model shortcut.

---

## 7. Files

| Path | Purpose |
| --- | --- |
| `backend/app/ai/model.py` | architecture + `build_model` |
| `backend/app/ai/preprocessing.py` | shared preprocessing |
| `backend/app/ai/inference.py` | checkpoint loading, prediction, quality check |
| `backend/app/ai/gradcam.py` | real Grad-CAM generation |
| `backend/app/scripts/train_model.py` | dataset parsing, training, evaluation |
| `data/model/dr_vision_ai_model.pth` | trained weights |
| `data/model/metrics.json` | metrics + training history |
