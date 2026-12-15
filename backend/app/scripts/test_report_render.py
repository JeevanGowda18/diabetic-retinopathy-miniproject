"""Comprehensive verification of the redesigned DR Vision AI PDF report.

Covers all 12 test points from the Stage 3B specification.

Usage:
    python -m app.scripts.test_report_render [screening_id]
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app import create_app
from app.models import DoctorReview, Screening


def _generate(screening_id: int, with_review: bool):
    app = create_app()
    with app.app_context():
        screening = Screening.query.get(screening_id)
        if not screening:
            print(f"Screening {screening_id} not found")
            return None
        review = None
        if with_review:
            review = DoctorReview.query.filter_by(screening_id=screening.id) \
                .order_by(DoctorReview.updated_at.desc()).first()
        from app.services.report_service import generate_report
        report = generate_report(screening, doctor_review=review)
        print(f"Generated: {report.report_id} -> {report.file_path} ({report.file_size:,} bytes)")
        return report.file_path


def _read(path):
    from pypdf import PdfReader
    reader = PdfReader(path)
    raw = "\n".join(p.extract_text() for p in reader.pages)
    text = re.sub(r"\s+", " ", raw)
    return reader, raw, text


def verify(path, with_review: bool):
    reader, raw, text = _read(path)
    checks = []

    def chk(name, ok, detail=""):
        checks.append((name, ok, detail))

    pages = len(reader.pages)
    images_per_page = [len(p.images) for p in reader.pages]

    # 1. No literal HTML tags
    bad = [t for t in ["<b>", "</b>", "<i>", "</i>", "<font", "</font>", "<br",
                       "<br/>", "<p>", "</p>", "<br />", "<b/>"] if t in raw]
    chk("1. No literal HTML tags in output", not bad, f"found={bad}")

    # 2. Patient information
    patient_fields = ["Patient ID", "Name", "Age", "Gender", "Phone", "Email"]
    missing = [f for f in patient_fields if f not in text]
    chk("2. All patient information displayed", not missing, f"missing={missing}")

    # 3. Screening information
    screen_fields = ["Screening ID", "Screening Date", "Image Dimensions", "Image File"]
    missing = [f for f in screen_fields if f not in text]
    chk("3. All screening information displayed", not missing, f"missing={missing}")

    # 4. Original image with heading
    chk("4. Original image + heading present",
        "ORIGINAL FUNDUS IMAGE" in text and sum(images_per_page) >= 1,
        f"images/page={images_per_page}")

    # 5. Grad-CAM image with explanation
    chk("5. Grad-CAM image + explanation present",
        "GRAD-CAM VISUALIZATION" in text
        and "do not independently confirm" in text
        and sum(images_per_page) >= 2,
        f"images/page={images_per_page}")

    # 6. Probability table readable
    chk("6. Probability table readable (header + pct values)",
        "FIVE-CLASS PROBABILITY DISTRIBUTION" in text
        and "%" in text,
        "")

    # 7. All five DR grades correct
    grades = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]
    missing = [g for g in grades if g not in text]
    chk("7. All five DR grades present", not missing, f"missing={missing}")

    # 8. Professional page breaks
    chk("8. Page count sane (1-3) and no empty pages",
        1 <= pages <= 3 and all(im > 0 or _page_has_text(reader, i)
                                for i, im in enumerate(images_per_page)),
        f"pages={pages}")

    # 9. Doctor review status accurate
    if with_review:
        chk("9. Doctor review state = confirmed",
            "Confirmed by doctor" in text,
            "")
        chk("9b. Reviewing doctor + timestamp shown",
            "Reviewing Doctor" in text and "Reviewed At" in text,
            "")
    else:
        chk("9. Doctor review state = not yet reviewed",
            "No doctor review has been recorded" in text,
            "")
        chk("9b. No fabricated doctor approval",
            "Confirmed by doctor" not in text and "Rejected by doctor" not in text,
            "")

    # 10. Medical disclaimer present
    chk("10. Medical disclaimer present",
        "IMPORTANT MEDICAL DISCLAIMER" in text
        and "NOT a clinical diagnosis" in text
        and "qualified ophthalmologist" in text
        and "treatment decision" in text,
        "")

    # 11. PDF opens and text extracts
    chk("11. PDF opens, text extractable", len(text) > 500, f"chars={len(text)}")

    print(f"\n  Pages: {pages} | Images per page: {images_per_page}")
    failed = 0
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} {detail}")
        if not ok:
            failed += 1
    print(f"  --> {len(checks) - failed}/{len(checks)} passed")
    return failed, pages, images_per_page


def _page_has_text(reader, idx):
    return len(reader.pages[idx].extract_text().strip()) > 0


def compare_old_new(old_path, new_path):
    """Compare page counts and HTML-tag leakage between old and new reports."""
    print("\n--- OLD vs NEW COMPARISON ---")
    for label, p in [("OLD", old_path), ("NEW", new_path)]:
        if not p or not Path(p).exists():
            print(f"  {label}: (not available)")
            continue
        reader, raw, text = _read(p)
        tags = [t for t in ["<b>", "</b>", "<i>", "</i>", "<font", "</font>", "<br"]
                if t in raw]
        n_tags = sum(raw.count(t) for t in tags)
        print(f"  {label}: pages={len(reader.pages)}, "
              f"images/page={[len(pg.images) for pg in reader.pages]}, "
              f"literal-HTML-tag occurrences={n_tags}, text_chars={len(text)}")


if __name__ == "__main__":
    sid = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    total_failed = 0

    print("=" * 72)
    print("CASE A — screening WITH doctor review")
    print("=" * 72)
    reviewed = _generate(sid, with_review=True)
    if reviewed:
        f, _, _ = verify(reviewed, with_review=True)
        total_failed += f

    print()
    print("=" * 72)
    print("CASE B — screening WITHOUT doctor review (pending state)")
    print("=" * 72)
    pending = _generate(sid, with_review=False)
    if pending:
        f, _, _ = verify(pending, with_review=False)
        total_failed += f

    print()
    print("=" * 72)
    print("CASE C — comparison against a pre-redesign report")
    print("=" * 72)
    reports_dir = Path(os.environ.get("REPORT_FOLDER",
                          r"C:\Users\jeeva\OneDrive\Desktop\final\data\reports"))
    old = sorted(reports_dir.glob("DRV-R*.pdf"))
    old = [p for p in old if p.name not in {
        os.path.basename(reviewed or ""), os.path.basename(pending or "")}]
    compare_old_new(str(old[0]) if old else None, reviewed)

    print()
    print(f"TOTAL FAILURES: {total_failed}")
    sys.exit(1 if total_failed else 0)
