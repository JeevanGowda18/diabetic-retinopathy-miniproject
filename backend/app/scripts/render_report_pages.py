"""Render PDF report pages to PNG images for visual inspection.

Usage:
    python -m app.scripts.render_report_pages <pdf_path> <output_dir>
"""
import sys
from pathlib import Path


def render(pdf_path: str, out_dir: str, zoom: float = 1.6):
    pdf = Path(pdf_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    try:
        import fitz  # PyMuPDF
        doc = fitz.open(pdf)
        paths = []
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            p = out / f"page_{i + 1}.png"
            pix.save(str(p))
            paths.append(str(p))
        doc.close()
        return paths, "pymupdf"
    except ImportError:
        pass

    try:
        from pdf2image import convert_from_path
        pages = convert_from_path(str(pdf), dpi=int(72 * zoom))
        paths = []
        for i, img in enumerate(pages):
            p = out / f"page_{i + 1}.png"
            img.save(str(p))
            paths.append(str(p))
        return paths, "pdf2image"
    except ImportError:
        pass

    # Fallback: Ghostscript via subprocess
    import shutil
    import subprocess
    gs = shutil.which("gs") or shutil.which("gswin64c")
    if gs:
        paths = []
        for i in range(1, 20):
            p = out / f"page_{i}.png"
            cmd = [gs, "-dNOPAUSE", "-dBATCH", "-sDEVICE=png16m", "-r110",
                   "-dFirstPage=%d" % i, "-dLastPage=%d" % i,
                   f"-sOutputFile={p}", str(pdf)]
            subprocess.run(cmd, capture_output=True)
            if p.exists():
                paths.append(str(p))
            else:
                break
        return paths, "ghostscript"

    return [], "none"


if __name__ == "__main__":
    pdf_path = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "report_pages"
    paths, engine = render(pdf_path, out_dir)
    print(f"Renderer: {engine}")
    for p in paths:
        print(p)
    if not paths:
        print("NO_RENDERER_AVAILABLE")
        sys.exit(3)
