"""Genuine Grad-CAM explainability for DR Vision AI.

Generates heatmaps from the actual trained model using the final
convolutional block (before pooling). The Grad-CAM corresponds to the
predicted class returned by the classifier.
"""
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
import torch
from matplotlib import cm

from app.ai.model import DRVisionAICNN
from app.ai.preprocessing import load_image_bgr
from app.config import Config


def _find_target_layer(model: DRVisionAICNN):
    """Find the last ConvBlock inside the features module for Grad-CAM."""
    target = None
    for module in model.modules():
        if isinstance(module, __import__("torch").nn.Sequential):
            for m in module:
                if isinstance(m, torch.nn.Conv2d):
                    target = m  # last conv2d wins (approx last block)
    # Prefer the last ConvBlock container in features
    if hasattr(model, "features"):
        convblocks = [m for m in model.features if isinstance(m, torch.nn.Sequential) and any(isinstance(x, torch.nn.Conv2d) for x in m)]
        if convblocks:
            target = convblocks[-1]
    return target


def generate_gradcam(image_path: str, predicted_class: int,
                     model=None, tensor: Optional[torch.Tensor] = None,
                     out_folder: Optional[Path] = None) -> dict:
    """
    Generate a real Grad-CAM heatmap + overlay for the given image and
    predicted class.

    Returns dict with:
      gradcamPath (str), overlayPath (str), heatmapSummary (dict)
    Raises RuntimeError on failure (no fake maps ever generated).
    """
    from app.ai.inference import ModelLoader

    if model is None or tensor is None:
        model, device = ModelLoader.load()
        if tensor is None:
            from app.ai.preprocessing import full_preprocess
            tensor, _ = full_preprocess(image_path, size=Config.MODEL_INPUT_SIZE)

    target = _find_target_layer(model)
    if target is None:
        raise RuntimeError("Could not locate a target convolutional layer for Grad-CAM in the model.")

    activations = []
    hook = target.register_forward_hook(lambda m, i, o: activations.append(o))
    model.eval()
    try:
        with torch.set_grad_enabled(True):
            logits = model(tensor.unsqueeze(0))
        hook.remove()
        feat = activations[0]
        # `feat` is a non-leaf tensor; retain its gradient before backward().
        feat.retain_grad()
        model.zero_grad(set_to_none=True)
        logits[0, int(predicted_class)].backward()
    finally:
        hook.remove()
        model.zero_grad(set_to_none=True)

    grads = feat.grad
    if grads is None:
        raise RuntimeError("Grad-CAM failed: no gradients captured from the model.")
    # Global-average-pool the gradients (classic Grad-CAM weights)
    weights = torch.mean(grads, dim=(0, 2, 3)).cpu().numpy()
    feat_np = feat.detach().cpu().numpy()[0]

    cam = np.zeros(feat_np.shape[1:], dtype=np.float32)
    for i, w in enumerate(weights):
        cam += w * feat_np[i]

    cam = np.maximum(cam, 0)
    if cam.max() > 0:
        cam /= cam.max()
    cam = cv2.resize(cam, (tensor.shape[2], tensor.shape[1]), interpolation=cv2.INTER_LINEAR)

    # Save the raw heatmap and the overlay using the original image.
    # The model input is aspect-preserving resized + centred padding, so crop
    # the CAM back to the content region before mapping it onto the photo.
    out_folder = Path(out_folder or Config.GRADCAM_FOLDER)
    out_folder.mkdir(parents=True, exist_ok=True)
    orig_bgr = load_image_bgr(image_path)
    orig_rgb = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2RGB)
    oh, ow = orig_rgb.shape[:2]

    # Keep display assets reasonably sized while preserving real detail.
    display_scale = min(1.0, 1024.0 / float(max(oh, ow)))
    if display_scale < 1.0:
        orig_rgb = cv2.resize(
            orig_rgb,
            (max(1, int(round(ow * display_scale))), max(1, int(round(oh * display_scale)))),
            interpolation=cv2.INTER_AREA,
        )
    dh, dw = orig_rgb.shape[:2]

    side = cam.shape[0]
    content_scale = side / float(max(oh, ow))
    cw = max(1, int(round(ow * content_scale)))
    ch = max(1, int(round(oh * content_scale)))
    x0 = (side - cw) // 2
    y0 = (side - ch) // 2
    cam_content = cam[y0:y0 + ch, x0:x0 + cw]
    cam_display = cv2.resize(cam_content, (dw, dh), interpolation=cv2.INTER_LINEAR)

    # Apply colormap (0-255) to the CAM
    try:
        import matplotlib
        hot = matplotlib.colormaps["hot"]
    except (AttributeError, KeyError):  # older matplotlib
        hot = cm.get_cmap("hot")
    heatmap = (hot(cam_display)[:, :, :3] * 255).astype(np.uint8)
    heatmap = cv2.GaussianBlur(heatmap, (5, 5), 0)

    overlay = np.clip(orig_rgb.astype(np.int16) * 0.5 + heatmap.astype(np.int16) * 0.6, 0, 255).astype(np.uint8)

    from app.utils.security import generate_id
    base = generate_id("G")  # e.g. DRV-Gxxxxxx
    heatmap_path = out_folder / f"{base}_heatmap.png"
    overlay_path = out_folder / f"{base}_overlay.png"

    cv2.imwrite(str(heatmap_path), cv2.cvtColor(heatmap, cv2.COLOR_RGB2BGR))
    cv2.imwrite(str(overlay_path), cv2.cvtColor(overlay, cv2.COLOR_RGB2BGR))

    return {
        "gradcamPath": str(overlay_path),
        "heatmapPath": str(heatmap_path),
        "overlayPath": str(overlay_path),
        "baseName": base,
        "heatmapSummary": {
            "meanActivation": float(np.mean(cam)),
            "maxActivation": float(np.max(cam)),
            "predictedClass": int(predicted_class),
        },
    }
