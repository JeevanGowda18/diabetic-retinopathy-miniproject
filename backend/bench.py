"""Quick benchmark: 5 consecutive predictions with public Keras model."""
import os, time, sys, numpy as np, cv2
from pathlib import Path

os.environ["KERAS_BACKEND"] = "torch"
import keras
from keras import layers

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
        self.conv = layers.Conv2D(1, kernel_size=7, padding="same", activation="sigmoid", use_bias=True, name="conv")
        self.d1.build((None, channels))
        self.d2.build((None, hidden))
        self.conv.build((None, input_shape[1], input_shape[2], 2))
        super().build(input_shape)
    def call(self, inputs):
        avg_pool = keras.ops.mean(inputs, axis=[1,2])
        max_pool = keras.ops.max(inputs, axis=[1,2])
        mlp = lambda x: self.d2(self.d1(x))
        channel = keras.ops.sigmoid(mlp(avg_pool) + mlp(max_pool))
        channel = keras.ops.reshape(channel, (-1,1,1,keras.ops.shape(inputs)[-1]))
        x = inputs * channel
        avg_sp = keras.ops.mean(x, axis=-1, keepdims=True)
        max_sp = keras.ops.max(x, axis=-1, keepdims=True)
        spatial = keras.ops.concatenate([avg_sp, max_sp], axis=-1)
        spatial = self.conv(spatial)
        return x * spatial
    def get_config(self):
        cfg = super().get_config(); cfg.update({"ratio": self.ratio}); return cfg

t0_load = time.time()
print("Loading model...")
p = Path("..\\data\\model\\public\\wijenayake_dr_efficientnetb0_cbam\\dr_448.keras")
model = keras.models.load_model(str(p), compile=False, safe_mode=False, custom_objects={"CBAM": CBAM})
print(f"Model loaded in {time.time()-t0_load:.2f}s (cached for subsequent calls)")

# preprocessing helpers - keep HWC format as model expects (None, 448, 448, 3)
def crop_black_border(img, tol=7):
    if img.ndim == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY) if img.shape[2]==3 else img[:,:,0]
        mask = gray > tol
        if not mask.any(): return img
        coords = np.argwhere(mask); y0,x0=coords.min(axis=0); y1,x1=coords.max(axis=0)+1
        return img[y0:y1,x0:x1]
    return img

def ben_graham_enhance(img_rgb, sigma):
    blur = cv2.GaussianBlur(img_rgb, (0,0), sigmaX=sigma, sigmaY=sigma)
    return cv2.addWeighted(img_rgb, 4, blur, -4, 128)

TEST_IMAGE = r"..\data\datasets\idrid\B. Disease Grading\1. Original Images\b. Testing Set\IDRiD_041.jpg"

print("5 consecutive predictions:")
for i in range(5):
    t0 = time.time()
    bgr = cv2.imread(TEST_IMAGE, cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    cropped = crop_black_border(rgb, 7)
    resized = cv2.resize(cropped, (448,448), interpolation=cv2.INTER_LINEAR)
    enhanced = ben_graham_enhance(resized, 20)
    # Model expects NHWC; keep HWC, just add batch dim
    arr = (enhanced.astype(np.float32)/255.0)  # shape (448,448,3)
    batch = arr.astype(np.float32)[np.newaxis, ...]  # shape (1, 448, 448, 3) CORRECT
    t_inf_start = time.time()
    y = model.predict(batch, verbose=0)
    # model.predict returns numpy array directly
    t_inf = time.time() - t_inf_start
    # y is already (1, 5) numpy array from predict
    prob = keras.activations.softmax(y[0]) if y.ndim==2 else keras.activations.softmax(y)[0]  # shape (5,)
    pred = int(np.argmax(prob))
    print(f"  Run {i+1:2d}: infer={t_inf*1000:6.1f}ms, pred={['No DR','Mild','Moderate','Severe','PDR'][pred]:8s}, conf={float(prob[pred]):.4f}, sum={prob.sum():.4f}")

print(f"\nModel already loaded (cached). Inference time per prediction ~{(t_inf*1000):.1f}ms (excludes preprocessing)")