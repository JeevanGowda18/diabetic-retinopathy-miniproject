"""Fundus image preprocessing pipeline for DR Vision AI.

Mirrors the pipeline used for inference.  Training scripts must import the
same functions to guarantee consistency.
"""
from typing import Tuple

import cv2
import numpy as np


def load_image_bgr(path: str) -> np.ndarray:
    """Load an image from disk with OpenCV (BGR, uint8). Raises ValueError on failure."""
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Could not read image from {path}")
    return img


def bgr_to_rgb(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def resize_with_aspect(img: np.ndarray, size: int = 384) -> Tuple[np.ndarray, float]:
    """Resize longest side to `size`, preserving aspect ratio. Returns (resized, scale)."""
    h, w = img.shape[:2]
    scale = size / max(h, w)
    new_w, new_h = int(round(w * scale)), int(round(h * scale))
    resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return resized, scale


def pad_to_square(img: np.ndarray, size: int = 384, value: int = 0) -> np.ndarray:
    """Pad a resized image to a square canvas (centred)."""
    h, w = img.shape[:2]
    if h == w:
        return img
    canvas = np.full((size, size, img.shape[2]) if img.ndim == 3 else (size, size), value, dtype=img.dtype)
    y = (size - h) // 2
    x = (size - w) // 2
    if img.ndim == 3:
        canvas[y:y + h, x:x + w, :] = img
    else:
        canvas[y:y + h, x:x + w] = img
    return canvas


def clahe_equalize(img: np.ndarray, clip_limit: float = 2.0, tile_grid=(8, 8)) -> np.ndarray:
    """Apply CLAHE to each channel of an RGB image (OpenCV best practice)."""
    img = img.astype(np.uint8)
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    l_channel, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid)
    l_channel = clahe.apply(l_channel)
    lab = cv2.merge([l_channel, a, b])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)


def denoise(img: np.ndarray, strength: int = 3) -> np.ndarray:
    """Mild Gaussian denoising for slightly blurred fundus images."""
    return cv2.GaussianBlur(img, (strength, strength), 0)


def adjust_illumination(img: np.ndarray, strength: float = 0.4) -> np.ndarray:
    """Mild illumination normalisation (avoid over-aggressive changes)."""
    blur = cv2.GaussianBlur(img, (0, 0), sigmaX=100)
    return cv2.addWeighted(img, 1.0, blur, -strength, 0)


def to_tensor(img_rgb: np.ndarray, mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)):
    """Convert HWC uint8 RGB image to CHW float32 tensor normalized with ImageNet stats."""
    import torch

    t = torch.from_numpy(img_rgb.astype(np.float32) / 255.0)
    t = t.permute(2, 0, 1)  # HWC -> CHW
    mean = torch.tensor(mean, dtype=torch.float32).view(3, 1, 1)
    std = torch.tensor(std, dtype=torch.float32).view(3, 1, 1)
    t = (t - mean) / std
    return t


def full_preprocess(path: str, size: int = 384, do_clahe: bool = True, do_denoise: bool = True):
    """
    Standard pipeline used for inference.
    Returns (tensor, metadata) where metadata contains shapes and flags.
    """
    img = load_image_bgr(path)
    h, w = img.shape[:2]
    rgb = bgr_to_rgb(img)

    resized, scale = resize_with_aspect(rgb, size=size)
    square = pad_to_square(resized, size=size, value=0)

    if do_clahe:
        square = clahe_equalize(square)
    if do_denoise:
        square = denoise(square, strength=3)

    tensor = to_tensor(square)
    meta = {
        "originalHeight": int(h),
        "originalWidth": int(w),
        "inputHeight": int(square.shape[0]),
        "inputWidth": int(square.shape[1]),
        "scale": float(scale),
        "clahe": bool(do_clahe),
        "denoise": bool(do_denoise),
    }
    return tensor, meta
