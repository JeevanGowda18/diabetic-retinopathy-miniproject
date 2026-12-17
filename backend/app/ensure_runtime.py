"""Ensure required runtime data and model file exist on startup.

If the model file is missing, this tries to download it from
MODEL_URL (env var). If no URL is set, the server starts anyway —
prediction endpoints will return a clear error until the model is
provided.
"""
from pathlib import Path
import os
import sys

try:
    import urllib.request
except ImportError:  # pragma: no cover
    urllib = None


def ensure_model(model_path: Path, model_url: str | None = None) -> bool:
    """Make sure the model file exists. Returns True if available."""
    if model_path.exists():
        return True
    if not model_url or not urllib:
        print(
            f"[WARNING] Model file not found at {model_path} and no MODEL_URL "
            f"configured. AI prediction endpoints will return an error.",
            file=sys.stderr,
        )
        return False
    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"[INFO] Downloading model from {model_url} ...")
    try:
        urllib.request.urlretrieve(model_url, str(model_path))
        print(f"[INFO] Model downloaded to {model_path}")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Failed to download model: {exc}", file=sys.stderr)
        return False


def ensure_runtime_dirs(paths: list[Path]) -> None:
    for p in paths:
        p.mkdir(parents=True, exist_ok=True)
