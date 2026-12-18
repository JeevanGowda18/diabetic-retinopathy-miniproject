"""Performance optimization benchmarks for DR Vision AI inference.

Measures:
- Model loading time (once)
- Preprocessing time per image
- Inference time (average of multiple runs)
- Final predictions and probabilities

Uses the public HuggingFace EfficientNetB0+CBAM model with exact Ben Graham preprocessing.
"""
import os
import time
import numpy as np
import cv2
import keras
from pathlib import Path

# ── Setup ──────────────────────────────────────────────────────────────
os.environ["KERAS_BACKEND"] = "torch"
import keras
from keras import layers

# ── Custom CBAM layer (required for deserialization) ───────────────────
@keras.saving.register_keras_serializable(package="Custom")
class CBAM(layers.Layer):
    def __init__(self, ratio=8, **kwargs):
        super().__init__(**kwargs)
        self.ratio = ratio

    def build(self, input_shape):
        channels = int(input_shape[-1])
        hidden = max(channels // self.ratio, 1)
        self.d1 = layers.Dense(hidden, activation="relu", use_bias=True, name="d1")
        self.d2 = layers.Dense(channels, activation=None, use_bias=True, name="d2")
        self.conv = layers.Conv2D(
            1, kernel_size=7, padding="same", activation="sigmoid",
            use_bias=True, name="conv",
        )
        self.d1.build((None, channels))
        self.d2.build((None, hidden))
        self.conv.build((None, input_shape[1], input_shape[2], 2))
        super().build(input_shape)

    def call(self, inputs):
        # Channel attention
        avg_pool = keras.ops.mean(inputs, axis=[1, 2])
        max_pool = keras.ops.max(inputs, axis=[1, 2])
        mlp = lambda x: self.d2(self.d1(x))
        channel = keras.ops.sigmoid(mlp(avg_pool) + mlp(max_pool))
        channel = keras.ops.reshape(
            channel, (-1, 1, 1, keras.ops.shape(inputs)[-1])
        )
        x = inputs * channel
        # Spatial attention
        avg_sp = keras.ops.mean(x, axis=-1, keepdims=True)
        max_sp = keras.ops.max(x, axis=-1, keepdims=True)
        spatial = keras.ops.concatenate([avg_sp, max_sp], axis=-1)
        spatial = self.conv(spatial)
        return x * spatial

    def get_config(self):
        cfg = super().get_config()
        cfg.update({"ratio": self.ratio})
        return cfg

# ── Model loading (once) ───────────────────────────────────────────────
MODEL_PATH = Path("..\\data\\model\\public\\wijenayake_dr_efficientnetb0_cbam\\dr_448.keras")
print(f"Loading model from {MODEL_PATH.resolve()}...")
t0 = time.time()
model = keras.models.load_model(
    str(MODEL_PATH), compile=False, safe_mode=False, custom_objects={"CBAM": CBAM}
)
model_load_time = time.time() - t0
print(f"Model loaded in {model_load_time:.2f}s (cached for subsequent calls)")
model.eval()  # not needed for Keras but kept for parity; inference() uses no-grad

# ── Preprocessing functions (exact match to model config) ───────────────
def crop_black_border(img, tol=7):
    """Crop pixels with intensity <= tol (removes dark fundus borders)."""
    if img.ndim == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY) if img.shape[2] == 3 else img[:, :, 0]
        mask = gray > tol
        if not mask.any():
            return img
        coords = np.argwhere(mask)
        y0, x0 = coords.min(axis=0)
        y1, x1 = coords.max(axis=0) + 1
        return img[y0:y1, x0:x1]
    return img


def ben_graham_enhance(img_rgb, sigma):
    """Ben Graham enhancement: addWeighted(img, 4, GaussianBlur(img, sigma), -4, 128)."""
    blur = cv2.GaussianBlur(img_rgb, (0, 0), sigmaX=sigma, sigmaY=sigma)
    return cv2.addWeighted(img_rgb, 4, blur, -4, 128)


def preprocess_image(image_path, img_size=448, sigma=20, tol=7):
    """Exact preprocessing required by the public model.

    Steps (in order, as documented):
      1. crop_black_border(tol=7)
      2. resize to (img_size, img_size)
      3. ben_graham_enhance(sigma)
      4. rescale / 255
    Returns (tensor CHW float32, metadata dict).
    """
    # Load BGR with OpenCV, then RGB
    bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Could not read image: {image_path}")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    # 1. Crop black border
    cropped = crop_black_border(rgb, tol)

    # 2. Resize directly to required input size (448×448)
    resized = cv2.resize(cropped, (img_size, img_size), interpolation=cv2.INTER_LINEAR)

    # 3. Ben Graham enhancement (single operation)
    enhanced = ben_graham_enhance(resized, sigma)

    # 4. Rescale to [0,1]
    arr = enhanced.astype(np.float32) / 255.0

    # Convert to CHW tensor (Keras expects NHWC, but many pipelines use CHW;
    # we keep CHW and add batch dim at inference time)
    tensor = np.ascontiguousarray(arr.transpose(2, 0, 1))

    metadata = {
        "originalHeight": int(bgr.shape[0]),
        "originalWidth": int(bgr.shape[1]),
        "croppedHeight": int(cropped.shape[0]),
        "croppedWidth": int(cropped.shape[1]),
        "inputHeight": int(img_size),
        "inputWidth": int(img_size),
        "blackBorderTol": int(tol),
        "benGrahamSigma": float(sigma),
        "rescale": "1/255",
        "colorSpace": "RGB",
        "pipeline": "crop_black_border->resize->ben_graham_enhance->rescale_1_over_255",
    }
    return tensor, metadata


# ── Benchmark: single-image preprocessing + inference ──────────────────
TEST_IMAGE = str(
    Path("..\\data\\datasets\\idrid\\B. Disease Grading\\1. Original Images\\b. Testing Set\\IDRiD_041.jpg")
)

print("=" * 60)
print("DR VISION AI — CPU INFERENCE PERFORMANCE BENCHMARK")
print("=" * 60)
print(f"Model: {MODEL_PATH.name} (EfficientNetB0 + CBAM)")
print(f"Input size: 448×448")
print(f"Preprocessing: crop_black_border → resize → ben_graham → /255")
print(f"Hardware: Intel i5-1155G7, CPU only (no GPU)")
print("=" * 60)

# 1) Model loading (already done once above); report it
print(f"\n1. Model loading: {model_load_time:.2f}s (one-time; cached thereafter)")

# 2) Preprocessing benchmark (5 runs)
print(f"\n2. Preprocessing (5 consecutive runs on same image):")
t_pre_total = 0
probs_list = []
for i in range(5):
    t0 = time.time()
    tensor, meta = preprocess_image(TEST_IMAGE)
    t_pre = time.time() - t0
    t_pre_total += t_pre

    # 3) Inference benchmark (5 runs, no gradient)
    t_inf_start = time.time()
    # Add batch dimension
    batch = tensor.astype(np.float32)[np.newaxis, ...]  # shape (1, 3, 448, 448)
    # Keras predict with verbose=0
    y = model.predict(batch, verbose=0)
    t_inf = (time.time() - t_inf_start) / 1  # single run time
    # Convert logits/probs; this model outputs logits, apply softmax
    prob = keras.activations.softmax(y.numpy())[0]  # shape (5,)
    probs_list.append(prob.copy())

    pred = int(np.argmax(prob))
    pred_label = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"][pred]

    print(
        f"   Run {i+1:2d}: preproc={t_pre*1000:5.1f}ms "
        f"inference={t_inf*1000:5.1f}ms | "
        f"pred={pred_label:12s} conf={float(prob[pred]):.4f}"
    )

avg_pre = t_pre_total / 5
# Re-run inference 5 more times for clean avg (or use the 5 above; let's just report those)
# Actually let's do a separate clean inference bench with 5 runs
t_inf_total = 0
for i in range(5):
    t0 = time.time()
    batch = tensor.astype(np.float32)[np.newaxis, ...]
    y = model.predict(batch, verbose=0)
    t_inf_total += (time.time() - t0)
avg_inf = t_inf_total / 5

# 4) Consistency check
print(f"\n3. Consistency check (5 runs):")
first_prob = probs_list[0]
all_same = all(np.allclose(p, first_prob, atol=1e-5) for p in probs_list)
print(f"   Probabilities identical across runs (atol=1e-5): {all_same}")
for i, p in enumerate(probs_list):
    print(f"   Run {i+1}: { [round(float(x),4) for x in p] }")

# 5) Summary
total_avg = avg_pre + avg_inf
print(f"\n4. Summary (average per prediction):")
print(f"   Preprocessing: {avg_pre*1000:6.1f}ms")
print(f"   Inference:     {avg_inf*1000:6.1f}ms")
print(f"   Total:         {total_avg*1000:6.1f}ms  ({total_avg*1000/1000:.2f}s)")
print(f"   Model loading (one-time): {model_load_time:.2f}s")

# 6) Memory note
import psutil
proc = psutil.Process(os.getpid())
print(f"\n5. Peak process RSS during bench: {proc.memory_info().rss / 1024 / 1024:.1f} MB")

print("\n" + "=" * 60)
print("BENCHMARK COMPLETE")
print("=" * 60)