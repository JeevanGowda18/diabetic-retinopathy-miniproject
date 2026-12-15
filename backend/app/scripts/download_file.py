"""Download a URL to a file with resume + retry. Usage:
    python scripts/download_file.py <url> <out_path>
"""
import sys
import time
from pathlib import Path

import requests


def download(url: str, out: Path, chunk_size=1024 * 1024, retries=8, resume=True):
    out.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, retries + 1):
        size = out.stat().st_size if (out.exists() and resume) else 0
        try:
            headers = {"Range": f"bytes={size}-"} if size else {}
            r = requests.get(url, stream=True, timeout=60, headers=headers)
            r.raise_for_status()
            total = None
            if "Content-Length" in r.headers:
                try:
                    total = int(r.headers["Content-Length"]) + size
                except ValueError:
                    total = None
            mode = "ab" if size and r.status_code == 206 else ("wb" if size else "wb")
            written = size
            with open(out, mode) as f:
                for chunk in r.iter_content(chunk_size):
                    if chunk:
                        f.write(chunk)
                        written += len(chunk)
                        if total and written % (20 * 1024 * 1024) < chunk_size:
                            print(f"  {out.name}: {written/1e6:.1f} MB / {(total/1e6):.1f} MB")
            print(f"Downloaded: {out} ({written/1e6:.1f} MB)")
            return out
        except Exception as exc:  # noqa: BLE001
            print(f"attempt {attempt} failed: {exc}")
            time.sleep(2)
    raise RuntimeError(f"Download failed after {retries} attempts: {url}")


if __name__ == "__main__":
    download(sys.argv[1], Path(sys.argv[2]))
