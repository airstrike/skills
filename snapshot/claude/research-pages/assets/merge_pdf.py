"""Assemble a research-pages PDF from text pages (one multi-page PDF printed from page_template.html) and vector chart
PDFs, in story order, at one page size. Charts are scaled, never rasterised.

    python3 merge_pdf.py out.pdf --title "Deck title" text.pdf:1 charts/a.pdf text.pdf:2 charts/b.pdf ...
`file.pdf:N` takes page N (1-based) of a multi-page PDF; a bare file takes its first page. Needs pypdf.
"""
import argparse
from pypdf import PdfReader, PdfWriter, Transformation, PageObject

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("pages", nargs="+")
ap.add_argument("--title", default=""); ap.add_argument("--w", type=float, default=11.0); ap.add_argument("--h", type=float, default=6.6)
a = ap.parse_args()
W, H = a.w * 72, a.h * 72
w, cache = PdfWriter(), {}
for spec in a.pages:
    f, _, n = spec.partition(":")
    src = cache.setdefault(f, PdfReader(f)).pages[int(n or 1) - 1]
    sw, sh = float(src.mediabox.width), float(src.mediabox.height)
    k = min(W / sw, H / sh)
    p = PageObject.create_blank_page(width=W, height=H)
    p.merge_transformed_page(src, Transformation().scale(k).translate((W - sw * k) / 2, H - sh * k))  # top-aligned
    w.add_page(p)
if a.title:
    w.add_metadata({"/Title": a.title})
w.write(a.out)
print(f"{a.out}: {len(w.pages)} pages")
