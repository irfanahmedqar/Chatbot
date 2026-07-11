"""Compile a candidate's uploaded documents into one verification PDF.

Images are drawn onto fitted pages; existing PDFs are merged in. Every document
type gets a labelled divider so HR can navigate the packet quickly."""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from PIL import Image

from .config import settings
from .document_config import CATEGORIES, DOC_BY_KEY, documents_in_category

PAGE_W, PAGE_H = A4
RED = (0xD3 / 255, 0x18 / 255, 0x20 / 255)


def _cover_pdf(candidate_name: str, candidate_email: str, doc_count: int) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFillColorRGB(*RED)
    c.rect(0, PAGE_H - 60 * mm, PAGE_W, 60 * mm, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 30)
    c.drawString(24 * mm, PAGE_H - 30 * mm, "Qarshi Industries")
    c.setFont("Helvetica", 14)
    c.drawString(24 * mm, PAGE_H - 40 * mm, "HR Document Verification Packet")

    c.setFillColorRGB(0.1, 0.1, 0.1)
    y = PAGE_H - 85 * mm
    c.setFont("Helvetica-Bold", 12)
    c.drawString(24 * mm, y, "Candidate")
    c.setFont("Helvetica", 14)
    c.drawString(24 * mm, y - 8 * mm, candidate_name)
    c.setFont("Helvetica", 11)
    c.setFillColorRGB(0.42, 0.45, 0.5)
    c.drawString(24 * mm, y - 15 * mm, candidate_email)

    c.setFillColorRGB(0.1, 0.1, 0.1)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(24 * mm, y - 32 * mm, "Documents included")
    c.setFont("Helvetica", 14)
    c.drawString(24 * mm, y - 40 * mm, f"{doc_count} file(s)")

    c.setFont("Helvetica-Bold", 12)
    c.drawString(24 * mm, y - 57 * mm, "Compiled")
    c.setFont("Helvetica", 14)
    c.drawString(24 * mm, y - 65 * mm, datetime.now().strftime("%d %b %Y, %H:%M"))

    c.setFillColorRGB(*RED)
    c.rect(0, 0, PAGE_W, 8 * mm, fill=1, stroke=0)
    c.showPage()
    c.save()
    return buf.getvalue()


def _divider_pdf(title: str, subtitle: str = "") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFillColorRGB(*RED)
    c.rect(24 * mm, PAGE_H / 2 + 6 * mm, 40 * mm, 3, fill=1, stroke=0)
    c.setFillColorRGB(0.1, 0.1, 0.1)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(24 * mm, PAGE_H / 2 - 6 * mm, title)
    if subtitle:
        c.setFillColorRGB(0.42, 0.45, 0.5)
        c.setFont("Helvetica", 12)
        c.drawString(24 * mm, PAGE_H / 2 - 16 * mm, subtitle)
    c.showPage()
    c.save()
    return buf.getvalue()


def _image_to_pdf_page(image_path: Path, caption: str) -> bytes | None:
    try:
        img = Image.open(image_path)
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
    except Exception as exc:  # noqa: BLE001
        print(f"[pdf] could not open image {image_path}: {exc}")
        return None

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    margin = 18 * mm
    caption_h = 12 * mm
    max_w = PAGE_W - 2 * margin
    max_h = PAGE_H - 2 * margin - caption_h

    iw, ih = img.size
    scale = min(max_w / iw, max_h / ih)
    draw_w, draw_h = iw * scale, ih * scale
    x = (PAGE_W - draw_w) / 2
    y = (PAGE_H - draw_h) / 2 - caption_h / 2

    tmp = io.BytesIO()
    img.save(tmp, format="JPEG", quality=85)
    tmp.seek(0)
    from reportlab.lib.utils import ImageReader
    c.drawImage(ImageReader(tmp), x, y, width=draw_w, height=draw_h)

    c.setFillColorRGB(0.42, 0.45, 0.5)
    c.setFont("Helvetica", 9)
    c.drawString(margin, margin - 2 * mm, caption)
    c.showPage()
    c.save()
    return buf.getvalue()


def _append_pdf_bytes(writer: PdfWriter, data: bytes) -> None:
    reader = PdfReader(io.BytesIO(data))
    for page in reader.pages:
        writer.add_page(page)


def compile_documents(candidate_name: str, candidate_email: str, documents) -> Path:
    """documents: iterable of ORM Document rows. Returns path to the compiled PDF."""
    documents = list(documents)
    writer = PdfWriter()
    _append_pdf_bytes(writer, _cover_pdf(candidate_name, candidate_email, len(documents)))

    # Group documents by their configured category/order for a tidy packet.
    docs_by_type: dict[str, list] = {}
    for d in documents:
        docs_by_type.setdefault(d.doc_type, []).append(d)

    for category in CATEGORIES:
        cat_docs = [dt for dt in documents_in_category(category) if dt["key"] in docs_by_type]
        if not cat_docs:
            continue
        _append_pdf_bytes(writer, _divider_pdf(category))
        for dtype in cat_docs:
            meta = DOC_BY_KEY[dtype["key"]]
            for doc in docs_by_type[dtype["key"]]:
                path = Path(doc.stored_path)
                caption = f"{meta['label']} — {doc.original_filename}"
                if not path.exists():
                    continue
                if path.suffix.lower() == ".pdf":
                    _append_pdf_bytes(writer, _divider_pdf(meta["label"], doc.original_filename))
                    try:
                        _append_pdf_bytes(writer, path.read_bytes())
                    except Exception as exc:  # noqa: BLE001
                        print(f"[pdf] could not merge {path}: {exc}")
                else:
                    page = _image_to_pdf_page(path, caption)
                    if page:
                        _append_pdf_bytes(writer, page)

    out_dir = settings.UPLOAD_DIR / "_compiled"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = candidate_email.replace("@", "_at_").replace(".", "_")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"verification_{safe}_{stamp}.pdf"
    with open(out_path, "wb") as f:
        writer.write(f)
    return out_path
