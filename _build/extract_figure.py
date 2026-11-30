#!/usr/bin/env python3
"""Cut a figure out of a paper PDF for the Publications page.

    python3 _build/extract_figure.py PAPER.pdf                      # Figure 1
    python3 _build/extract_figure.py PAPER.pdf --fig 3              # another figure
    python3 _build/extract_figure.py PAPER.pdf --page 2 --rect 36,194,560,626   # by hand (PDF points)
    python3 _build/extract_figure.py PAPER.pdf --out assets/img/pubs/Name26CoauthorJournal.jpg

The script finds the caption ("Fig. 1", "Figure 1", "FIG. 1" ...), takes the graphics above it,
trims the white margin and saves a JPEG (default: assets/img/pubs/<pdf name>.jpg). Then set
"image": "pubs/<file>.jpg" on the paper in _build/data/publications.json and run build.py.

Always look at the result: layouts with the caption beside the figure, or figures collected
at the end of a manuscript, need --page and --rect. Needs two packages that build.py does
not:  pip install pymupdf pillow
"""
import argparse, os, re, sys

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        sys.exit("This tool needs PyMuPDF and Pillow:  pip install pymupdf pillow")
from PIL import Image, ImageChops

CAP = re.compile(r'^\s*(?:Fig(?:ure)?\.?|FIG\.?|FIGURE|Scheme|SCHEME)\s*(\d+)\b')

def trim(im, pad=10, thr=14):
    bg = Image.new('RGB', im.size, (255, 255, 255))
    diff = ImageChops.difference(im.convert('RGB'), bg).convert('L').point(lambda v: 255 if v > thr else 0)
    bb = diff.getbbox()
    if not bb: return im
    x0, y0, x1, y1 = bb
    return im.crop((max(0, x0-pad), max(0, y0-pad), min(im.width, x1+pad), min(im.height, y1+pad)))

VERB = re.compile(r'^\s*(?:\([a-zA-Z]\)|[a-zA-Z]\b)?[\s,]*(?:shows?|illustrates?|presents?|displays?|depicts?|compares?|demonstrates?|summari[sz]es?|is|are|and|also|gives?|plots?|reveals?|provides?)\b')
def find_caption(doc, num=1, maxpages=40):
    cands = []
    for pno in range(min(len(doc), maxpages)):
        page = doc[pno]
        for b in page.get_text('blocks'):
            if b[6] != 0: continue
            m = CAP.match(b[4])
            if not (m and int(m.group(1)) == num and len(b[4].strip()) > 12): continue
            rest = b[4][m.end():]
            if rest[:1] in '(,;' or VERB.match(rest): continue
            score = 2 if rest.lstrip()[:1] in '.:|' or rest[:1] in '.:|' else 1
            cands.append((score, -pno, pno, fitz.Rect(b[:4])))
    if not cands: return None, None
    best = max(c[0] for c in cands)
    for c in sorted(cands, key=lambda c: c[2]):
        if c[0] == best: return c[2], c[3]

def figure_rect(page, cap):
    pr = page.rect
    blocks = [b for b in page.get_text('blocks') if b[6] == 0]
    hdr = pr.y0 + 28
    for b in blocks:
        r = fitz.Rect(b[:4]); t = b[4].strip()
        if r.y1 < pr.y0 + 0.095 * pr.height and len(t) < 170 and not CAP.match(t): hdr = max(hdr, r.y1)
    body = []
    for b in blocks:
        r = fitz.Rect(b[:4]); t = b[4].strip()
        if r == cap or CAP.match(t): continue
        if len(t) >= 170 and r.y0 > hdr - 1: body.append(r)
    top = hdr + 1
    for r in body:
        if r.y1 <= cap.y0 + 2:
            ov = min(r.x1, cap.x1) - max(r.x0, cap.x0)
            if ov > 0.4 * min(r.width, cap.width): top = max(top, r.y1)
    band = fitz.Rect(pr.x0, top, pr.x1, cap.y0)
    g = []
    for info in page.get_image_info():
        r = fitz.Rect(info['bbox']) & band
        if not r.is_empty and r.width > 8 and r.height > 8: g.append(r)
    try:
        for d in page.get_drawings():
            r = fitz.Rect(d['rect'])
            if r.is_empty or r.is_infinite: continue
            if min(r.width, r.height) < 1.6 and max(r.width, r.height) > 90: continue      # rules
            if r.width * r.height > 0.7 * pr.width * pr.height: continue                # page background
            if r.y0 >= band.y0 - 2 and r.y1 <= band.y1 + 3 and (r.width > 2 or r.height > 2): g.append(r)
    except Exception: pass
    if g:
        # cluster rects that touch (within 14 pt)
        parent = list(range(len(g)))
        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]; i = parent[i]
            return i
        ex = [r + (-14, -14, 14, 14) for r in g]
        order = sorted(range(len(g)), key=lambda i: ex[i].x0)
        for ii, i in enumerate(order):
            for j in order[ii+1:]:
                if ex[j].x0 > ex[i].x1: break
                if ex[i].intersects(ex[j]): parent[find(i)] = find(j)
        cl = {}
        for i, r in enumerate(g):
            k = find(i); cl[k] = (cl[k] | r) if k in cl else fitz.Rect(r)
        cls = list(cl.values())
        pick = [c for c in cls if min(c.x1, cap.x1 + 20) - max(c.x0, cap.x0 - 20) > 0.25 * c.width and c.width * c.height > 400]
        if not pick: pick = [max(cls, key=lambda c: c.width * c.height)]
        u = fitz.Rect(pick[0])
        for c in pick[1:]: u |= c
        for b in blocks:
            r = fitz.Rect(b[:4])
            if r.y0 >= band.y0 - 1 and r.y1 <= band.y1 + 1 and len(b[4].strip()) < 120 and r.intersects(u + (-24, -24, 24, 24)) and not CAP.match(b[4]):
                u |= r
        for r in body:                                  # body text beside the figure: cut it off
            if r.intersects(u):
                if r.x0 > u.x0 + 0.45 * u.width: u.x1 = min(u.x1, r.x0 - 3)
                elif r.x1 < u.x0 + 0.55 * u.width: u.x0 = max(u.x0, r.x1 + 3)
        u = (u + (-4, -4, 4, 4)) & band
        if u.width > 60 and u.height > 40: return u, 'gfx'
    return fitz.Rect(max(pr.x0, cap.x0 - 4), top, min(pr.x1, cap.x1 + 4), cap.y0), 'band'

def render(page, rect, long_side=1600):
    z = min(4.0, long_side / max(rect.width, rect.height))
    z = max(z, 1.5)
    pix = page.get_pixmap(matrix=fitz.Matrix(z, z), clip=rect, alpha=False)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    im = trim(im)
    if max(im.size) > long_side:
        s = long_side / max(im.size); im = im.resize((round(im.width*s), round(im.height*s)), Image.LANCZOS)
    return im


def main():
    ap = argparse.ArgumentParser(description="Cut a figure out of a paper PDF.")
    ap.add_argument("pdf")
    ap.add_argument("--fig", type=int, default=1, help="figure number (default 1)")
    ap.add_argument("--page", type=int, help="page number, with --rect")
    ap.add_argument("--rect", help="x0,y0,x1,y1 in PDF points, with --page")
    ap.add_argument("--out", help="output JPEG (default assets/img/pubs/<pdf name>.jpg)")
    ap.add_argument("--size", type=int, default=1400, help="longest side in pixels (default 1400)")
    a = ap.parse_args()
    doc = fitz.open(a.pdf)
    if a.page and a.rect:
        page = doc[a.page - 1]
        rect = fitz.Rect([float(v) for v in a.rect.split(",")])
        how = "manual"
    else:
        pno, cap = find_caption(doc, a.fig)
        if cap is None:
            sys.exit(f"No caption for figure {a.fig} found; use --page and --rect.")
        page = doc[pno]
        rect, how = figure_rect(page, cap)
    im = render(page, rect, long_side=a.size)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    name = re.sub(r"[^A-Za-z0-9_-]+", "", os.path.splitext(os.path.basename(a.pdf))[0]) + ".jpg"
    out = a.out or os.path.join(root, "assets", "img", "pubs", name)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    im.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    note = "" if how != "band" else "  (no graphics found above the caption: check the result)"
    print(f"{out}: page {page.number + 1}, {im.width}x{im.height} px, "
          f"rect {[round(v) for v in rect]}{note}")


if __name__ == "__main__":
    main()
