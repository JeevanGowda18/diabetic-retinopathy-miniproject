"""Genuine Gradient-weighted Class Activation Mapping (Grad-CAM) for DRVisionAICNN."""
from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np
import torch


@dataclass
class GradCAMOutput:
    heatmap_norm: np.ndarray      # 2D float32 [0, 1] matching padded 384x384 canvas
    heatmap_bgr: np.ndarray       # Colorized heatmap matching original aspect image
    overlay_bgr: np.ndarray       # Blended overlay matching original aspect image
    target_class: int
    explanation: str


def compute_real_gradcam(
    model,
    input_tensor: torch.Tensor,
    padded_bgr: np.ndarray,
    crop_box: tuple[int, int, int, int],
    target_class: int | None = None,
) -> GradCAMOutput:
    """
    Computes genuine Grad-CAM directly from model target-layer activations and gradients.
    Never produces synthetic or decorative heatmaps.
    """
    target_layer = model.gradcam_target_layer()
    activations_box: list[torch.Tensor] = []
    gradients_box: list[torch.Tensor] = []

    def fwd_hook(_module, _inp, out):
        activations_box.append(out.detach())

    def bwd_hook(_module, _grad_in, grad_out):
        gradients_box.append(grad_out[0].detach())

    fwd_handle = target_layer.register_forward_hook(fwd_hook)
    bwd_handle = target_layer.register_full_backward_hook(bwd_hook)

    try:
        model.eval()
        tensor = input_tensor.clone().detach().requires_grad_(True)
        model.zero_grad(set_to_none=True)

        logits = model(tensor)
        if target_class is None:
            target_class = int(torch.argmax(logits, dim=1).item())

        score = logits[0, target_class]
        score.backward()

        if not activations_box or not gradients_box:
            raise RuntimeError("Grad-CAM hooks did not capture activations or gradients.")

        acts = activations_box[0][0]      # [C, H, W]
        grads = gradients_box[0][0]       # [C, H, W]

        weights = torch.mean(grads, dim=(1, 2))  # [C]
        cam = torch.zeros(acts.shape[1:], dtype=acts.dtype, device=acts.device)
        for ch_idx in range(acts.shape[0]):
            cam += weights[ch_idx] * acts[ch_idx]

        cam_np = cam.cpu().numpy()
        cam_np = np.maximum(cam_np, 0.0)
        max_val = float(np.max(cam_np))
        if max_val > 1e-8:
            cam_np = (cam_np / max_val).astype(np.float32)
        else:
            cam_np = np.zeros_like(cam_np, dtype=np.float32)
    finally:
        fwd_handle.remove()
        bwd_handle.remove()
        model.zero_grad(set_to_none=True)

    canvas_h, canvas_w = padded_bgr.shape[:2]
    cam_resized = cv2.resize(cam_np, (canvas_w, canvas_h), interpolation=cv2.INTER_CUBIC)
    cam_resized = np.clip(cam_resized, 0.0, 1.0)

    # Extract unpadded region matching original fundus aspect ratio
    x0, y0, nw, nh = crop_box
    cam_crop = cam_resized[y0 : y0 + nh, x0 : x0 + nw]
    img_crop = padded_bgr[y0 : y0 + nh, x0 : x0 + nw]

    # Spatial region attribution summary from actual Grad-CAM values
    explanation = _summarize_cam_regions(cam_crop)

    heatmap_u8 = np.uint8(255 * cam_crop)
    heatmap_bgr = cv2.applyColorMap(heatmap_u8, cv2.COLORMAP_JET)

    # Mask black outer background pixels so overlay stays clean over retinal tissue
    gray_crop = cv2.cvtColor(img_crop, cv2.COLOR_BGR2GRAY)
    retina_mask = (gray_crop > 10).astype(np.float32)[..., None]
    blended = (img_crop.astype(np.float32) * (1.0 - 0.45 * retina_mask) + heatmap_bgr.astype(np.float32) * (0.45 * retina_mask))
    overlay_bgr = np.clip(blended, 0, 255).astype(np.uint8)

    return GradCAMOutput(
        heatmap_norm=cam_resized,
        heatmap_bgr=heatmap_bgr,
        overlay_bgr=overlay_bgr,
        target_class=target_class,
        explanation=explanation,
    )


def _summarize_cam_regions(cam_crop: np.ndarray) -> str:
    h, w = cam_crop.shape[:2]
    if h < 4 or w < 4 or float(np.max(cam_crop)) <= 1e-6:
        return "Grad-CAM activations are uniformly low across the field; model attribution is diffuse."

    cy0, cy1 = int(h * 0.25), int(h * 0.75)
    cx0, cx1 = int(w * 0.25), int(w * 0.75)
    center_mean = float(np.mean(cam_crop[cy0:cy1, cx0:cx1]))

    mh, mw = h // 2, w // 2
    quadrants = {
        "Superior-Left": float(np.mean(cam_crop[:mh, :mw])),
        "Superior-Right": float(np.mean(cam_crop[:mh, mw:])),
        "Inferior-Left": float(np.mean(cam_crop[mh:, :mw])),
        "Inferior-Right": float(np.mean(cam_crop[mh:, mw:])),
    }
    peak_quad, peak_val = max(quadrants.items(), key=lambda kv: kv[1])
    focus_zone = (
        "central macular/posterior pole zone"
        if center_mean >= peak_val * 0.95
        else f"{peak_quad} quadrant"
    )
    return (
        f"Gradient-weighted activations concentrated primarily in the {focus_zone} "
        f"(central mean {center_mean:.2f}, peak quadrant {peak_quad}: {peak_val:.2f}). "
        "Grad-CAM highlights regions influencing model logits and does not replace lesion-level clinical inspection."
    )
