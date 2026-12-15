"""Robust IDRiD grading dataset fetcher.

The Zenodo endpoint intermittently resets long connections. This wrapper keeps
resuming from the current byte offset until the file reaches its advertised
size, then verifies the ZIP central directory.

Usage:
    python -m app.scripts.fetch_idrid
    python -m app.scripts.fetch_idrid --out <path>
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import zipfile
from pathlib import Path

import requests

URL = (
    "https://zenodo.org/api/records/17219542/files/"
    "B.%20Disease%20Grading.zip/content"
)
EXPECTED_SIZE = 212_405_123
DEFAULT_OUT = (
    Path(__file__).resolve().parents[3] / "data" / "datasets" / "idrid" / "idrid_grading.zip"
)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fetch(url: str, out: Path, expected: int | None, chunk: int = 512 * 1024) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    attempt = 0
    while True:
        size = out.stat().st_size if out.exists() else 0
        if expected and size >= expected:
            break
        attempt += 1
        if attempt > 400:
            raise SystemExit("Giving up after 400 resume attempts")
        try:
            headers = {"Range": f"bytes={size}-"} if size else {}
            with requests.get(url, stream=True, timeout=(30, 120), headers=headers) as r:
                if r.status_code not in (200, 206):
                    raise RuntimeError(f"HTTP {r.status_code}")
                if size and r.status_code == 200:
                    log("server ignored Range; restarting from zero")
                    size = 0
                mode = "ab" if size and r.status_code == 206 else "wb"
                written = size
                last_report = time.time()
                with open(out, mode) as f:
                    for block in r.iter_content(chunk):
                        if not block:
                            continue
                        f.write(block)
                        written += len(block)
                        if time.time() - last_report > 10:
                            pct = f" ({written / expected * 100:.1f}%)" if expected else ""
                            log(f"{written / 1e6:.1f} MB{pct}")
                            last_report = time.time()
            log(f"stream ended at {out.stat().st_size / 1e6:.1f} MB")
        except Exception as exc:  # noqa: BLE001
            log(f"attempt {attempt} interrupted: {type(exc).__name__}: {exc}")
            time.sleep(3)

    final = out.stat().st_size
    if expected and final != expected:
        raise SystemExit(f"Size mismatch: {final} != {expected}")
    log(f"download complete: {out} ({final / 1e6:.1f} MB)")

    try:
        with zipfile.ZipFile(out) as zf:
            bad = zf.testzip()
            names = zf.namelist()
        if bad:
            raise SystemExit(f"ZIP corrupt at member {bad}")
        log(f"ZIP verified: {len(names)} members")
    except zipfile.BadZipFile as exc:
        raise SystemExit(f"Downloaded file is not a valid ZIP: {exc}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--expected", type=int, default=EXPECTED_SIZE)
    args = ap.parse_args()
    fetch(args.url, Path(args.out), args.expected)


if __name__ == "__main__":
    sys.exit(main())
