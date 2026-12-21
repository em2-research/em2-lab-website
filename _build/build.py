#!/usr/bin/env python3
"""
Static site generator for www.em2-lab.com  (Python 3.8+, standard library only).

    python3 _build/build.py            # rebuild the site in place (repo root)
    python3 _build/build.py --check    # validate the data files only
    python3 _build/build.py --preview DIR   # flat, self-contained copy for a hosted single-page preview

Content lives in _build/data/*.json. Edit those, run this script, commit.
The beam-time/ folder is never read or written by this script.
"""
import datetime
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "_build" / "data"
PREVIEW = "--preview" in sys.argv
OUT = Path(sys.argv[sys.argv.index("--preview") + 1]).resolve() if PREVIEW else ROOT

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
NAV = [("Research", "Research/"), ("Facilities", "Facilities/"), ("Publications", "Publication/"), ("Team", "Team/"),
       ("News", "News/"), ("Teaching", "Teaching/"), ("Join us", "Join-us/")]
# preview builds are flat (research.html, ...) so one hosted page can swap between them
PREVIEW_PAGES = {"": "index.html", "Research/": "research.html", "Facilities/": "facilities.html", "film/": "film.html", "Publication/": "publications.html", "Team/": "team.html",
                 "News/": "news.html", "Join-us/": "join.html", "Teaching/": "teaching.html"}
NEWS_CATS = [("award", "Awards & honors"), ("research", "Papers & press"), ("people", "People"),
             ("event", "Talks & events"), ("life", "Lab life")]


# ----------------------------------------------------------------- data
def load(name):
    path = DATA / f"{name}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"\n  {path.name}: JSON error on line {e.lineno}, column {e.colno}: {e.msg}\n"
                 f"  (most often a missing or extra comma, or a quote that was not closed)\n")


SITE = load("site")
PUBS = sorted(load("publications"), key=lambda p: -p["id"])
TOPICS = load("topics")
COVERS = load("covers")
NEWS = sorted(load("news"), key=lambda n: n["date"], reverse=True)
PEOPLE = load("people")
RESEARCH = load("research")
PAGES = load("pages")
PRESS = load("press")
FACILITIES = load("facilities")

PUB_BY_ID = {p["id"]: p for p in PUBS}
TOPIC_BY_ID = {t["id"]: t for t in TOPICS}
COVER_BY_ID = {c["id"]: c for c in COVERS}
PRESS_BY_PUB = {}
for _item in PRESS:
    if _item.get("pub"):
        PRESS_BY_PUB.setdefault(_item["pub"], []).append(_item)
PRESS_SECTIONS = [("commentary", "Journal commentary and research highlights"), ("institutional", "Institutional and society news"),
                  ("journalism", "Science journalism"), ("awards", "Awards and recognition")]


def validate():
    errors = []
    ids = [p["id"] for p in PUBS]
    if len(ids) != len(set(ids)):
        errors.append("publications.json: duplicate id")
    for p in PUBS:
        for key in ("title", "url", "authors", "journal", "citation", "year", "topics"):
            if key not in p:
                errors.append(f"publication {p.get('id')}: missing \"{key}\"")
        for t in p.get("topics", []):
            if t not in TOPIC_BY_ID:
                errors.append(f"publication {p['id']}: unknown topic \"{t}\" (see topics.json)")
        if p.get("cover") and p["cover"] not in COVER_BY_ID:
            errors.append(f"publication {p['id']}: unknown cover \"{p['cover']}\" (see covers.json)")
        img = p.get("image")
        if img and not img.startswith("http") and not (ROOT / "assets/img" / img).exists():
            errors.append(f"publication {p['id']}: image assets/img/{img} not found")
    for c in COVERS:
        if c["pub"] not in PUB_BY_ID:
            errors.append(f"cover {c['id']}: publication {c['pub']} not found")
    for n in NEWS:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", n["date"]):
            errors.append(f"news {n['date']}: date must be YYYY-MM-DD")
        if n["category"] not in dict(NEWS_CATS):
            errors.append(f"news {n['date']}: unknown category \"{n['category']}\"")
        for img in n.get("images", []):
            if not img.startswith("http") and not (ROOT / "assets/img" / img).exists():
                errors.append(f"news {n['date']}: image assets/img/{img} not found")
    for item in PRESS:
        if item.get("pub") and item["pub"] not in PUB_BY_ID:
            errors.append(f"press \"{item['title'][:40]}\": publication {item['pub']} not found")
        if item["section"] not in dict(PRESS_SECTIONS):
            errors.append(f"press \"{item['title'][:40]}\": unknown section \"{item['section']}\"")
    for d in RESEARCH["directions"]:
        if d["topic"] not in TOPIC_BY_ID:
            errors.append(f"research {d['id']}: unknown topic \"{d['topic']}\"")
        for i in d["pubs"]:
            if i not in PUB_BY_ID:
                errors.append(f"research {d['id']}: publication {i} not found")
    if errors:
        sys.exit("Data problems:\n  - " + "\n  - ".join(errors))


# ----------------------------------------------------------------- helpers
def esc(s):
    return html.escape(str(s), quote=True)


def _md_plain(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"<em>\1</em>", s)
    return s


def md(text):
    """Tiny inline Markdown: [text](url), **bold**, *italic*."""
    stash = []

    def link(m):
        stash.append(f'<a href="{esc(m.group(2))}">{_md_plain(m.group(1))}</a>')
        return f"\x00{len(stash) - 1}\x00"

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    s = _md_plain(s)
    return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], s)


def md_block(text):
    """Paragraphs and '- ' bullet lists, one per line."""
    out, items = [], []
    for line in text.split("\n"):
        if line.startswith("- "):
            items.append(f"<li>{md(line[2:])}</li>")
            continue
        if items:
            out.append("<ul>" + "".join(items) + "</ul>")
            items = []
        if line.strip():
            out.append(f"<p>{md(line)}</p>")
    if items:
        out.append("<ul>" + "".join(items) + "</ul>")
    return "\n".join(out)


def nice_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{MONTHS[m - 1]} {d}, {y}"


def file_hash(rel_path):
    p = ROOT / rel_path
    return hashlib.sha1(p.read_bytes()).hexdigest()[:8] if p.exists() else "0"


class Ctx:
    """Knows how deep a page sits, so every link can be relative."""

    def __init__(self, depth, absolute=False):
        self.rel = "" if PREVIEW else ("/" if absolute else "../" * depth)

    def href(self, target=""):
        if PREVIEW:
            return PREVIEW_PAGES[target]
        return (self.rel + target) or "./"

    def asset(self, path):
        url = f"{self.rel}assets/{path}"
        return url if PREVIEW else f"{url}?v={file_hash('assets/' + path)}"

    def img(self, path):
        if path.startswith("http"):
            return path
        if path.startswith("beam-time/"):
            return self.rel + path
        return f"{self.rel}assets/img/{path}"

    def beam(self):
        return SITE["beam_time"]["live_url"] if PREVIEW else self.rel + SITE["beam_time"]["url"]


def first_author(p):
    if p.get("cite_as"):
        return p["cite_as"]
    names = [re.sub(r"[*†]", "", a).strip() for a in re.split(r",| and ", p["authors"]) if a.strip()]
    last = names[0].split()[-1]
    if len(names) == 1:
        return last
    if len(names) == 2:
        return f"{last} and {names[1].split()[-1]}"
    return f"{last} et al."


def short_cite(p):
    return f"{first_author(p)}, <i>{esc(p['journal'])}</i> ({p['year']})"


def pub_flags(p):
    flags = []
    if p.get("cover"):
        flags.append("cover")
    if p.get("links") or PRESS_BY_PUB.get(p["id"]):
        flags.append("press")
    if p.get("note"):
        flags.append("highlight")
    if p.get("status") == "preprint":
        flags.append("preprint")
    return flags


# ----------------------------------------------------------------- shared chrome
def layout(ctx, *, path, title, description, body, page_id, scripts=(), og_image="site/og.jpg"):
    full_title = title if page_id == "home" else f"{title} · (EM)² Lab"
    canonical = f"{SITE['url']}/{path}"
    current = ' aria-current="page"'
    nav = "".join(
        f'<a href="{ctx.href(t)}"{current if page_id == t else ""}>{esc(label)}</a>'
        for label, t in NAV)
    names = ("analytics.js", "site.js",) + tuple(scripts) + (("preview-nav.js",) if PREVIEW else ())
    script_tags = "".join(f'<script src="{ctx.asset("js/" + s)}" defer></script>' for s in names)
    social = "".join(f'<li><a href="{esc(s["url"])}" rel="me noopener">{esc(s["label"])}</a></li>' for s in SITE["social"])
    affil = "".join(f'<li><a href="{esc(a["url"])}" rel="noopener">{esc(a["label"])}</a></li>' for a in SITE["affiliations"])
    pages = "".join(f'<li><a href="{ctx.href(t)}">{esc(label)}</a></li>' for label, t in NAV)
    c = SITE["contact"]
    year = datetime.date.today().year
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="(EM)² Lab | Penn State">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{SITE['url']}/assets/img/{og_image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@em2_lab">
<meta name="theme-color" content="#080a0e">
<link rel="icon" type="image/png" href="{ctx.img('site/favicon.png')}">
<link rel="apple-touch-icon" href="{ctx.img('site/touch-icon.png')}">
<link rel="preload" href="{ctx.rel}assets/fonts/newsreader-latin-opsz-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{ctx.rel}assets/fonts/ibm-plex-sans-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{ctx.asset('css/site.css')}">
<script>document.documentElement.classList.add('js')</script>
</head>
<body class="page-{page_id.strip('/').lower() or 'home'}">
<a class="skip" href="#main">Skip to content</a>
<header class="nav" id="top">
  <div class="frame nav-row">
    <a class="brand" href="{ctx.href()}" aria-label="(EM)² Lab home">
      <img src="{ctx.img('site/favicon.png')}" alt="" width="30" height="30">
      <span class="brand-name">(EM)<sup>2</sup> Lab</span>
      <span class="brand-sub">Penn State</span>
    </a>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="nav-links" aria-label="Menu"><span></span><span></span></button>
    <nav class="nav-links" id="nav-links" aria-label="Main">
      {nav}
      <a class="nav-beam" href="{ctx.beam()}">Beam Time <span aria-hidden="true">▸</span></a>
    </nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="footer">
  <div class="frame footer-grid">
    <div class="footer-about">
      <p class="footer-brand">(EM)<sup>2</sup> Lab</p>
      <p>{esc(SITE['long_name'])}</p>
      <p class="footer-addr">{esc(c['office'])}<br>{esc(SITE['institution'])}<br>{esc(c['address'])}</p>
      <p><a href="mailto:{esc(c['email'])}">{esc(c['email'])}</a><br>{esc(c['phone'])}</p>
    </div>
    <div>
      <p class="label">Site</p>
      <ul>{pages}<li><a href="{ctx.beam()}">Beam Time</a></li></ul>
    </div>
    <div>
      <p class="label">Elsewhere</p>
      <ul>{social}</ul>
    </div>
    <div>
      <p class="label">Penn State</p>
      <ul>{affil}</ul>
    </div>
  </div>
  <div class="frame footer-base">
    <p>© {year} (EM)<sup>2</sup> Research Lab, {esc(SITE['institution'])}</p>
    <p><a href="#top">Back to top ↑</a></p>
  </div>
</footer>
<dialog class="lightbox" id="lightbox" aria-label="Figure">
  <button type="button" class="lightbox-close" aria-label="Close">×</button>
  <figure><img alt=""><figcaption></figcaption></figure>
</dialog>
{script_tags}
</body>
</html>
"""


def page_head(eyebrow, title, lede=""):
    lede_html = f'<p class="lede">{md(lede)}</p>' if lede else ""
    return f"""<section class="page-head">
  <div class="frame">
    <p class="eyebrow">{esc(eyebrow)}</p>
    <h1>{title}</h1>
    {lede_html}
  </div>
</section>"""


def award_rows(items, highlight_only=False):
    rows = []
    for r in items:
        if highlight_only and not r.get("highlight"):
            continue
        text = md(r["text"])
        if r.get("who"):
            text = f'<strong>{esc(r["who"])}</strong> · {text}'
        if r.get("url"):
            text = f'<a href="{esc(r["url"])}">{text}</a>'
        rows.append(f'<li><span class="recog-year">{r["year"]}</span><span>{text}</span></li>')
    return "".join(rows)


def topic_chip(tid, tag="span", extra=""):
    t = TOPIC_BY_ID[tid]
    return f'<{tag} class="chip" data-topic="{tid}" style="--c:{t["color"]}"{extra}>{esc(t["short"])}</{tag}>'


def figure_button(ctx, src, alt, caption="", cls="fig"):
    return (f'<button type="button" class="{cls}" data-zoom="{esc(ctx.img(src))}" data-caption="{esc(caption)}" '
            f'aria-label="Enlarge figure"><img src="{esc(ctx.img(src))}" alt="{esc(alt)}" loading="lazy" decoding="async"></button>')


# ----------------------------------------------------------------- publications
def pub_html(ctx, p, compact=False):
    flags = pub_flags(p)
    badges = []
    if p.get("status") == "preprint":
        badges.append('<li class="badge">Preprint</li>')
    if p.get("cover"):
        c = COVER_BY_ID[p["cover"]]
        badges.append(f'<li class="badge badge-cover"><a href="{esc(c["issue_url"])}">Cover · {esc(c["issue"])}</a></li>')
    for item in PRESS_BY_PUB.get(p["id"], []):
        badges.append(f'<li class="badge badge-press"><a href="{esc(item["url"])}" title="{esc(item["title"])}">{esc(item["badge"])} ↗</a></li>')
    for link in p.get("links", []):
        badges.append(f'<li class="badge badge-press"><a href="{esc(link["url"])}">{esc(link["label"])} ↗</a></li>')
    if p.get("note"):
        badges.append(f'<li class="badge badge-note">{esc(p["note"])}</li>')
    chips = "".join(f"<li>{topic_chip(t)}</li>" for t in p["topics"])
    fig = ""
    if p.get("image") and not compact:
        cap = f"{first_author(p)}, {p['journal']} ({p['year']})"
        fig = figure_button(ctx, p["image"], f"Figure from {first_author(p)}, {p['journal']} {p['year']}", cap, "pub-fig")
    search = " ".join([p["title"], re.sub(r"[*†]", "", p["authors"]), p["journal"], str(p["year"])]).lower()
    venue = f'<i>{esc(p["journal"])}</i> {esc(p["citation"])}'
    return f"""<article class="pub{' has-fig' if fig else ''}" id="pub-{p['id']}" data-id="{p['id']}" data-year="{p['year']}" data-topics="{' '.join(p['topics'])}" data-journal="{esc(p['journal'])}" data-flags="{' '.join(flags)}" data-search="{esc(search)}">
  <span class="pub-num" aria-hidden="true">{p['id']:02d}</span>
  <div class="pub-body">
    <h3 class="pub-title"><a href="{esc(p['url'])}">{esc(p['title'])}</a></h3>
    <p class="pub-authors">{md(p['authors'])}</p>
    <p class="pub-venue">{venue}</p>
    <ul class="pub-meta">{''.join(badges)}{chips}</ul>
  </div>
{'  ' + fig if fig else ''}
</article>"""


def cover_html(ctx, c):
    p = PUB_BY_ID[c["pub"]]
    position = f' · {esc(c["position"])}' if c.get("position") else ""
    return f"""<article class="cover">
  <a class="cover-art" href="{esc(c['issue_url'])}" aria-label="{esc(c['journal'])}, {esc(c['issue'])} cover">
    <span class="cover-fallback"><b>{esc(c['journal'])}</b><i>{esc(c['issue'])}</i><u>On the cover</u></span>
    <img src="{esc(ctx.img(c['image']))}" alt="Cover of {esc(c['journal'])}, {esc(c['issue'])}" loading="lazy" decoding="async" referrerpolicy="no-referrer">
  </a>
  <div class="cover-text">
    <p class="label">{esc(c['journal'])} · {esc(c['issue'])}{position}</p>
    <h3><a href="{esc(c['issue_url'])}">{esc(c['headline'])}</a></h3>
    <p class="cover-paper">{esc(c['volume'])}. Paper: <a href="{esc(p['url'])}">{esc(p['title'])}</a></p>
    <p class="cover-credit">{esc(c['credit'])}</p>
  </div>
</article>"""


def build_publications(ctx):
    preprints = [p for p in PUBS if p.get("status") == "preprint"]
    papers = [p for p in PUBS if p.get("status") != "preprint"]
    years = sorted({p["year"] for p in papers}, reverse=True)
    groups = []
    if preprints:
        groups.append(("Preprints", preprints))
    for y in years:
        groups.append((str(y), [p for p in papers if p["year"] == y]))
    groups_html = "".join(
        f'<section class="pub-group"><h2 class="pub-group-title" id="g-{esc(label.lower())}">{esc(label)} <span>{len(items)}</span></h2>'
        f'<div class="pub-list">{"".join(pub_html(ctx, p) for p in items)}</div></section>'
        for label, items in groups)
    topic_filters = "".join(
        f'<button type="button" class="chip chip-btn" data-topic="{t["id"]}" style="--c:{t["color"]}" aria-pressed="false">{esc(t["short"])} '
        f'<span>{sum(1 for p in PUBS if t["id"] in p["topics"])}</span></button>' for t in TOPICS)
    covers = "".join(cover_html(ctx, c) for c in COVERS)
    meta = json.dumps({"topics": [{"id": t["id"], "label": t["label"]} for t in TOPICS],
                       "journal_priority": SITE.get("journal_priority", [])})
    body = page_head("Publications", "Papers from the group and our collaborations",
                     f"Group members are in **bold**. Switch the view to browse by year, research area or journal.")
    body += f"""
<section class="section section-tight" aria-labelledby="covers-h">
  <div class="frame">
    <h2 class="eyebrow" id="covers-h">On the cover</h2>
    <div class="covers">{covers}</div>
  </div>
</section>
<section class="section section-tight" aria-labelledby="pubs-h">
  <div class="frame">
    <h2 class="visually-hidden" id="pubs-h">All publications</h2>
    <div class="pub-tools" id="pub-tools">
      <div class="tool-row">
        <div class="seg" role="group" aria-label="Group publications by">
          <span class="seg-label">Group by</span>
          <button type="button" data-group="year" aria-pressed="true">Year</button>
          <button type="button" data-group="topic" aria-pressed="false">Research area</button>
          <button type="button" data-group="journal" aria-pressed="false">Journal</button>
        </div>
        <div class="seg" role="group" aria-label="Layout">
          <span class="seg-label">Show as</span>
          <button type="button" data-layout="list" aria-pressed="true">List</button>
          <button type="button" data-layout="gallery" aria-pressed="false">Gallery</button>
        </div>
        <label class="search"><span class="visually-hidden">Search publications</span>
          <input type="search" id="pub-search" placeholder="Search title, author, journal, year" autocomplete="off">
        </label>
      </div>
      <div class="tool-row tool-filters" role="group" aria-label="Filter by research area">
        {topic_filters}
        <button type="button" class="chip chip-btn chip-flag" data-flag="featured" aria-pressed="false">Covers & press <span>{sum(1 for p in PUBS if p.get('cover') or p.get('links') or p.get('note') or PRESS_BY_PUB.get(p['id']))}</span></button>
      </div>
      <p class="pub-count" id="pub-count" aria-live="polite">{len(PUBS)} publications</p>
    </div>
    <div class="pub-groups" id="pub-groups" data-layout="list">{groups_html}</div>
    <p class="pub-empty" id="pub-empty" hidden>No publications match. <button type="button" class="linklike" id="pub-reset">Clear filters</button></p>
    <div class="sponsors">
      <p class="label">Our research is supported by</p>
      <img src="{ctx.img(SITE['sponsors']['image'])}" alt="{esc(', '.join(SITE['sponsors']['names']))}" width="938" height="238" loading="lazy">
    </div>
  </div>
</section>
<script type="application/json" id="pub-meta">{meta}</script>"""
    return layout(ctx, path="Publication/", page_id="Publication/", title="Publications",
                  description=f"All {len(PUBS)} publications from the (EM)² Lab at Penn State, browsable by year, research topic or journal.",
                  body=body, scripts=("pubs.js",))


# ----------------------------------------------------------------- home
def news_item_html(ctx, n, compact=False):
    imgs = ""
    if n.get("images") and not compact:
        imgs = '<div class="news-figs">' + "".join(
            figure_button(ctx, i, "Photo for this news item", "", "news-fig") for i in n["images"]) + "</div>"
    cat = dict(NEWS_CATS)[n["category"]]
    return f"""<article class="news-item" data-cat="{n['category']}" data-year="{n['date'][:4]}">
  <p class="news-meta"><time datetime="{n['date']}">{nice_date(n['date'])}</time><span class="news-cat">{esc(cat)}</span></p>
  <div class="news-body">{md_block(n['text'])}{imgs}</div>
</article>"""


def build_home(ctx):
    def card(d, cls):
        return f"""<a class="{cls}" href="{ctx.href('Research/')}#{d['id']}">
  <span class="dir-img"><img src="{ctx.img(d['card_image'])}" alt="" loading="lazy" decoding="async"></span>
  <span class="dir-body"><span class="label">{esc(d['kicker'])}</span>
  <span class="dir-title">{esc(d['title'])}</span>
  <span class="dir-text">{esc(d['card'])}</span></span>
</a>"""
    dirs = "".join(card(d, "dir-card") for d in RESEARCH["directions"] if d.get("core"))
    more_dirs = "".join(card(d, "dir-card dir-card-small") for d in RESEARCH["directions"] if not d.get("core"))
    covers = "".join(cover_html(ctx, c) for c in COVERS)
    selected = "".join(pub_html(ctx, PUB_BY_ID[i]) for i in SITE["home_selected"])
    news = "".join(news_item_html(ctx, n, compact=True) for n in NEWS[:5])
    recog = award_rows(SITE["recognition"], highlight_only=True)
    bt = SITE["beam_time"]
    gp = SITE["home_group_photo"]
    facts = "".join(f"<li>{esc(f)}</li>" for f in SITE["facts"])
    body = f"""<section class="hero" id="hero">
  <canvas class="hero-scan" id="scan" aria-hidden="true"></canvas>
  <div class="hero-shade" aria-hidden="true"></div>
  <div class="frame hero-grid">
    <div class="hero-copy">
      <p class="eyebrow">Electron Microscopy for Extreme Materials Research Lab</p>
      <h1><b>E</b>lectron <b>M</b>icroscopy <span>for</span> <b>E</b>xtreme <b>M</b>aterials</h1>
      <p class="lede">{esc(SITE['lede'])}</p>
      <p class="cta">
        <a class="btn btn-solid" href="{ctx.href('film/')}?play=1"><span aria-hidden="true">▶</span> Watch the film</a>
        <a class="btn" href="{ctx.href('Research/')}">Explore our research</a>
        <a class="btn" href="{ctx.href('Publication/')}">Publications</a>
        <a class="btn" href="{ctx.href('Join-us/')}">Join us</a>
      </p>
    </div>
    <aside class="detector" aria-label="Simulated diffraction detector">
      <canvas id="nbed" width="220" height="220" aria-hidden="true"></canvas>
      <dl class="readout">
        <div><dt>Probe</dt><dd id="r-pos">0.0, 0.0 nm</dd></div>
        <div><dt>Grain</dt><dd id="r-grain">G1</dd></div>
        <div><dt>Rotation</dt><dd id="r-rot">0.0°</dd></div>
        <div><dt>Strain</dt><dd id="r-strain">+0.00%</dd></div>
      </dl>
      <p class="detector-note">Simulated 4D-STEM scan of a polycrystal. Move the probe: every position has its own diffraction pattern.</p>
    </aside>
  </div>
  <div class="frame hero-foot" aria-hidden="true"><span class="scalebar" id="scalebar">2 nm</span></div>
</section>
<section class="facts" aria-label="At a glance"><div class="frame"><ul>{facts}</ul></div></section>

<section class="section" aria-labelledby="research-h">
  <div class="frame">
    <div class="section-head">
      <p class="eyebrow">Research</p>
      <h2 id="research-h">What the atoms do when materials are pushed to the limit</h2>
      <p>Our core research focuses on materials in extreme environments, high-performance materials, and methods to reveal their structure and behavior at the nanoscale and atomic scale. The same microscopy supports collaborations in electronics, energy, sustainability and photonics.</p>
    </div>
    <div class="dir-grid">{dirs}</div>
    <div class="dir-grid dir-grid-small">{more_dirs}</div>
  </div>
</section>

<section class="section section-alt" aria-labelledby="covers-home-h">
  <div class="frame">
    <div class="section-head">
      <p class="eyebrow">On the cover</p>
      <h2 id="covers-home-h">Journal covers featuring our papers</h2>
    </div>
    <div class="covers">{covers}</div>
  </div>
</section>

<section class="section" aria-labelledby="selected-h">
  <div class="frame">
    <div class="section-head section-head-row">
      <div><p class="eyebrow">Selected publications</p>
      <h2 id="selected-h">Recent work led by the group</h2></div>
      <a class="more" href="{ctx.href('Publication/')}">All publications →</a>
    </div>
    <div class="pub-list">{selected}</div>
  </div>
</section>

<section class="section section-alt" aria-labelledby="news-h">
  <div class="frame">
    <div>
      <div class="section-head section-head-row">
        <div><p class="eyebrow">News</p><h2 id="news-h">Latest from the lab</h2></div>
        <a class="more" href="{ctx.href('News/')}">All news →</a>
      </div>
      <div class="news-list news-compact">{news}</div>
    </div>
  </div>
</section>

<section class="section" aria-labelledby="join-h">
  <div class="frame duo">
    <a class="feature" href="{ctx.href('Join-us/')}">
      <img src="{ctx.img(gp['image'])}" alt="{esc(gp['caption'])}" loading="lazy" decoding="async">
      <span class="feature-text"><span class="label">Join us</span>
      <span class="feature-title" id="join-h">Openings for Ph.D. students and undergraduate researchers</span>
      <span class="dir-text">We welcome students from physics, chemistry, materials science and mechanical engineering who like experiments and are willing to code.</span>
      <span class="more">How to apply →</span></span>
    </a>
    <a class="feature" href="{ctx.beam()}">
      <img src="{ctx.img(bt['image'])}" alt="Beam Time! You are the microscope. Survive your PhD." loading="lazy" decoding="async">
      <span class="feature-text"><span class="label">Outreach · free browser game</span>
      <span class="feature-title">Learn how a TEM works by playing one</span>
      <span class="dir-text">{esc(bt['text'])}</span>
      <span class="more">Play Beam Time ▸</span></span>
    </a>
  </div>
</section>

<section class="section section-tight" aria-label="Sponsors">
  <div class="frame sponsors">
    <p class="label">Our research is supported by</p>
    <img src="{ctx.img(SITE['sponsors']['image'])}" alt="{esc(', '.join(SITE['sponsors']['names']))}" width="938" height="238" loading="lazy">
  </div>
</section>"""
    title = "(EM)² Lab Website" if PREVIEW else "(EM)² Lab | Electron Microscopy for Extreme Materials, Penn State"
    return layout(ctx, path="", page_id="home", title=title,
                  description=SITE["description"], body=body, scripts=("hero.js",))


# ----------------------------------------------------------------- film
def film_player(ctx, cover, alt, caption=""):
    """The film behind a cover picture: nothing of the video is fetched until the button is pressed."""
    cap = f"<figcaption>{esc(caption)}</figcaption>" if caption else ""
    return f"""<figure class="film-player">
      <div class="film-stage" data-youtube="{esc(PAGES['film']['youtube_id'])}">
        <img src="{ctx.img(cover)}" alt="{esc(alt)}" width="1600" height="900" decoding="async">
        <button type="button" class="film-play" aria-label="Play the film (1 minute 37 seconds, with sound)"><span class="film-play-icon" aria-hidden="true"></span><span>Play the film · 1:37</span></button>
      </div>{cap}</figure>"""


def build_film(ctx):
    f = PAGES["film"]
    interactive = "film-interactive.html" if PREVIEW else "interactive.html"
    text = "".join(f"<p>{md(x)}</p>" for x in f["text"])
    body = page_head("Film", esc(f["title"]), f["lede"]) + f"""
<section class="section section-tight">
  <div class="frame">
    {film_player(ctx, f['cover'], f['cover_alt'])}
    <div class="film-notes">
      <div class="prose">{text}<p class="film-credits">{esc(f['credits'])}</p></div>
      <div class="film-alt">
        <p class="label">Interactive version</p>
        <p>The same film rendered live in your browser, sharper than the video. It needs WebGL and a reasonably recent computer.</p>
        <p><a class="btn" href="{interactive}" target="_blank" rel="noopener">Open the interactive version</a></p>
      </div>
    </div>
  </div>
</section>"""
    return layout(ctx, path="film/", page_id="film/", title="Film",
                  description="From campus to atom: a 97-second title film from the (EM)² Lab at Penn State.", body=body)


# ----------------------------------------------------------------- facilities
def facility_card(ctx, it):
    tags = "".join(f"<li>{esc(x)}</li>" for x in it.get("tags", []))
    specs = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in it.get("specs", []))
    aka = f' <span class="fac-aka">({esc(it["aka"])})</span>' if it.get("aka") else ""
    body = f"""<p class="label">{esc(it.get('maker', ''))}</p>
  <h3>{esc(it['name'])}{aka}</h3>
  {f'<ul class="terms">{tags}</ul>' if tags else ''}
  {f'<dl class="fac-specs">{specs}</dl>' if specs else ''}
  {f'<p class="fac-text">{md(it["text"])}</p>' if it.get('text') else ''}"""
    if it.get("image"):
        fig = f"""<figure class="fac-img"><img src="{ctx.img(it['image'])}" alt="{esc(it.get('image_alt', ''))}" loading="lazy" decoding="async">
    <figcaption>{esc(it.get('image_caption', ''))}</figcaption></figure>"""
        cls = "fac-card fac-card-wide has-img" if it.get("wide") else "fac-card has-img-top"
        return f'<article class="{cls}">{fig}<div class="fac-body">{body}</div></article>'
    return f'<article class="fac-card{" fac-card-wide" if it.get("wide") else ""}">{body}</article>'


def build_facilities(ctx):
    f = FACILITIES
    li = f["lead_image"]
    body = page_head("Facilities", esc(f["title"]), f["lede"]) + f"""
<section class="section section-tight">
  <div class="frame">
    {film_player(ctx, li['src'], li['alt'], li['caption'])}
    <p class="fac-note">{md(f['note'])}</p>
  </div>
</section>"""
    for g in f["groups"]:
        cards = "".join(facility_card(ctx, it) for it in g["items"])
        gi = g.get("image")
        side = f"""<figure class="fac-img fac-side"><img src="{ctx.img(gi['src'])}" alt="{esc(gi['alt'])}" loading="lazy" decoding="async"><figcaption>{esc(gi['caption'])}</figcaption></figure>""" if gi else ""
        intro = f"<p>{md(g['intro'])}</p>" if g.get("intro") else ""
        body += f"""
<section class="section section-tight fac-group" id="{esc(g['id'])}" aria-labelledby="{esc(g['id'])}-h">
  <div class="frame">
    <div class="section-head"><p class="eyebrow">{esc(g['eyebrow'])}</p><h2 id="{esc(g['id'])}-h">{esc(g['title'])}</h2>{intro}</div>
    {side}
    <div class="fac-grid">{cards}</div>
  </div>
</section>"""
    return layout(ctx, path="Facilities/", page_id="Facilities/", title="Facilities",
                  description="Electron microscopes, in situ TEM holders, focused ion beams and scanning electron microscopes used by the (EM)² Lab in Penn State's Materials Characterization Lab.", body=body)


# ----------------------------------------------------------------- research
def build_research(ctx):
    intro = RESEARCH["intro"]
    index = "".join(f'<li><a href="#{d["id"]}"><span>{i:02d}</span>{esc(d["title"])}</a></li>'
                    for i, d in enumerate(RESEARCH["directions"], 1))
    blocks = []
    for i, d in enumerate(RESEARCH["directions"], 1):
        figs = []
        for f in d["figures"]:
            p = PUB_BY_ID[f["pub"]]
            hover = f' data-hover="{esc(ctx.img(f["hover"]))}"' if f.get("hover") else ""
            figs.append(f"""<figure class="plate{' plate-dark' if f.get('dark') else ''}">
  <button type="button" class="fig" data-zoom="{esc(ctx.img(f['image']))}" data-caption="{esc(f['caption'])}"{hover} aria-label="Enlarge figure"><img src="{esc(ctx.img(f['image']))}" alt="{esc(f['caption'])}" loading="lazy" decoding="async"></button>
  <figcaption>{esc(f['caption'])} <a href="{esc(p['url'])}">{short_cite(p)}</a></figcaption>
</figure>""")
        findings = "".join(f"<li>{md(x)}</li>" for x in d["findings"])
        papers = "".join(
            f'<li><a href="{esc(PUB_BY_ID[j]["url"])}">{esc(PUB_BY_ID[j]["title"])}</a> <span>{short_cite(PUB_BY_ID[j])}</span></li>'
            for j in d["pubs"])
        links = "".join(f'<a class="more" href="{esc(l["url"])}">{esc(l["label"])} ↗</a>' for l in d.get("links", []))
        blocks.append(f"""<section class="direction" id="{d['id']}" aria-labelledby="{d['id']}-h">
  <div class="direction-text">
    <p class="eyebrow"><span class="dir-no">{i:02d}</span>{esc(d['kicker'])}</p>
    <h2 id="{d['id']}-h">{esc(d['title'])}</h2>
    <p class="direction-summary">{esc(d['summary'])}</p>
    <ul class="findings">{findings}</ul>
    <details class="key-papers" open>
      <summary>Key papers</summary>
      <ul>{papers}</ul>
    </details>
    <p class="direction-links"><a class="more" href="{ctx.href('Publication/')}#topic-{d['topic']}">All papers in this area →</a>{links}</p>
  </div>
  <div class="direction-figs">{''.join(figs)}</div>
</section>""")
    body = page_head("Research", esc(intro["title"])) + f"""
<section class="section section-tight">
  <div class="frame research-intro">
    <div class="prose">{''.join(f'<p>{esc(t)}</p>' for t in intro['text'])}</div>
    <nav class="research-index" aria-label="Research directions"><p class="label">Directions</p><ol>{index}</ol></nav>
  </div>
</section>
<div class="frame directions">{''.join(blocks)}</div>"""
    return layout(ctx, path="Research/", page_id="Research/", title="Research",
                  description="Research directions of the (EM)² Lab: materials in extreme environments, 4D-STEM, short-range order in complex alloys, radiation damage and IM3D, and elastic strain engineering.",
                  body=body)


# ----------------------------------------------------------------- team
def photo_html(ctx, m, size=480):
    if not m.get("photo"):
        return ""
    thumb = "site/people/" + m["photo"].rsplit(".", 1)[0] + ".jpg"
    alt_attr = ""
    if m.get("photo_alt"):
        alt_attr = f' data-alt="{ctx.img("site/people/" + m["photo_alt"].rsplit(".", 1)[0] + ".jpg")}"'
    return (f'<span class="portrait"{alt_attr}><img src="{ctx.img(thumb)}" alt="{esc(m["name"])}" '
            f'width="{size}" height="{size}" loading="lazy" decoding="async"></span>')


def member_html(ctx, m):
    rows = [f'<p class="member-bg">{esc(m["background"])}</p>']
    if m.get("note"):
        rows.append(f'<p class="member-note">{md(m["note"])}</p>')
    if m.get("research"):
        rows.append(f'<p class="member-research"><span class="label">Research</span>{esc(m["research"])}</p>')
    if m.get("time"):
        rows.append(f'<p class="member-note">{esc(m["time"])}</p>')
    if m.get("now"):
        rows.append(f'<p class="member-note"><span class="label">Now</span>{esc(m["now"])}</p>')
    if m.get("office"):
        rows.append(f'<p class="member-office">{esc(m["office"])}</p>')
    return f'<article class="member">{photo_html(ctx, m)}<h3>{esc(m["name"])}</h3>{"".join(rows)}</article>'


def build_team(ctx):
    pi = PEOPLE["pi"]
    links = " ".join(f'<a href="{esc(l["url"])}">{esc(l["label"])}</a>' for l in pi["links"])
    recog = award_rows(SITE["recognition"], highlight_only=True)
    advisee = award_rows(SITE["advisee_awards"])
    groups = "".join(
        f'<section class="team-group" aria-labelledby="{g["id"]}-h"><h2 class="eyebrow" id="{g["id"]}-h">{esc(g["title"])}</h2>'
        f'<div class="member-grid">{"".join(member_html(ctx, m) for m in g["members"])}</div></section>'
        for g in PEOPLE["groups"])
    alumni = "".join(member_html(ctx, m) for m in PEOPLE["alumni"])
    body = page_head("Team", "The people behind the microscope",
                     "The group around Prof. Yang Yang at Penn State, and the people who have moved on. Hover or tap a portrait to meet the person outside the lab.")
    body += f"""
<section class="section section-tight">
  <div class="frame">
    <article class="pi">
      {photo_html(ctx, pi)}
      <div class="pi-text">
        <p class="eyebrow">{esc(pi['role'])}</p>
        <h2>{esc(pi['name'])}</h2>
        <p class="pi-title">{esc(pi['title'])}</p>
        <p class="pi-bio">{esc(pi['bio'])}</p>
        <dl class="pi-contact">
          <div><dt>Email</dt><dd><a href="mailto:{esc(pi['email'])}">{esc(pi['email'])}</a></dd></div>
          <div><dt>Phone</dt><dd>{esc(pi['phone'])}</dd></div>
          <div><dt>Office</dt><dd>{esc(pi['office'])}</dd></div>
        </dl>
        <p class="pi-links">{links}</p>
      </div>
      <div class="pi-recog" id="honors">
        <p class="label">Honors and awards</p>
        <ul class="recog recog-cols">{recog}</ul>
      </div>
    </article>
    {groups}
    <section class="team-group" aria-labelledby="alumni-h"><h2 class="eyebrow" id="alumni-h">Alumni</h2>
      <div class="member-grid">{alumni}</div></section>
    <section class="team-group" aria-labelledby="advisee-h"><h2 class="eyebrow" id="advisee-h">Awards to group members</h2>
      <ul class="recog recog-cols">{advisee}</ul></section>
  </div>
</section>"""
    return layout(ctx, path="Team/", page_id="Team/", title="Team",
                  description="Members of the (EM)² Lab at Penn State, led by Prof. Yang Yang.", body=body)


# ----------------------------------------------------------------- news
def build_news(ctx):
    years = sorted({n["date"][:4] for n in NEWS}, reverse=True)
    groups = "".join(
        f'<section class="news-year" id="y{y}" data-year="{y}"><h2>{y}</h2><div class="news-list">'
        + "".join(news_item_html(ctx, n) for n in NEWS if n["date"][:4] == y) + "</div></section>" for y in years)
    cats = '<button type="button" class="chip chip-btn" data-cat="all" aria-pressed="true">All</button>' + "".join(
        f'<button type="button" class="chip chip-btn" data-cat="{c}" aria-pressed="false">{esc(label)} '
        f'<span>{sum(1 for n in NEWS if n["category"] == c)}</span></button>' for c, label in NEWS_CATS)
    jump = "".join(f'<li><a href="#y{y}">{y}</a></li>' for y in years)

    def press_item(item):
        meta = [esc(x) for x in (item.get("authors"), item["outlet"], item.get("kind")) if x]
        about = ""
        if item.get("pub"):
            pub = PUB_BY_ID[item["pub"]]
            about = f'<p class="press-about">On: <a href="{ctx.href("Publication/")}#pub-{pub["id"]}">{esc(pub["title"])}</a></p>'
        note = f'<p class="press-note">{esc(item["note"])}</p>' if item.get("note") else ""
        return f"""<article class="news-item press-item">
  <p class="news-meta">{esc(item.get('date', 'Undated'))}</p>
  <div class="news-body"><h3><a href="{esc(item['url'])}">{esc(item['title'])}</a></h3>
  <p class="press-meta">{' · '.join(meta)}</p>{about}{note}</div>
</article>"""

    press = "".join(
        f'<section class="news-year press-section"><h2>{esc(label)} <span>{sum(1 for i in PRESS if i["section"] == key)}</span></h2>'
        f'<div class="news-list">{"".join(press_item(i) for i in PRESS if i["section"] == key)}</div></section>'
        for key, label in PRESS_SECTIONS)
    body = page_head("News", "Lab notebook", "Papers, awards, arrivals, defenses and the occasional ice cream, plus what journals and newsrooms have written about our work.")
    body += f"""
<section class="section section-tight">
  <div class="frame">
    <div class="seg news-switch" id="news-switch" role="group" aria-label="Show">
      <button type="button" data-panel="lab" aria-pressed="true">Lab news <span>{len(NEWS)}</span></button>
      <button type="button" data-panel="press" aria-pressed="false">Press and commentary <span>{len(PRESS)}</span></button>
    </div>
  </div>
  <div class="frame news-layout" id="panel-lab">
    <aside class="news-side">
      <div class="tool-filters" id="news-filters" role="group" aria-label="Filter news">{cats}</div>
      <nav aria-label="Jump to year"><p class="label">Jump to</p><ul class="year-jump">{jump}</ul></nav>
    </aside>
    <div class="news-main" id="news-main">{groups}</div>
  </div>
  <div class="frame press-layout" id="press">
    <p class="press-intro">Journal commentary, institutional news and science reporting on our publications and awards.</p>
    {press}
  </div>
</section>"""
    return layout(ctx, path="News/", page_id="News/", title="News",
                  description="News from the (EM)² Lab at Penn State: awards, publications, people and events, with press coverage and journal commentary.", body=body)


# ----------------------------------------------------------------- join / teaching
def build_join(ctx):
    j = PAGES["join"]
    c = SITE["contact"]
    challenges = "".join(f'<li><h3>{esc(x["title"])}</h3><p>{esc(x["text"])}</p></li>' for x in j["challenges"])
    openings = "".join(f'<article class="opening"><h3>{esc(o["title"])}</h3><p>{esc(o["text"])}</p></article>' for o in j["openings"])
    links = "".join(f'<li><a href="{esc(l["url"])}">{esc(l["label"])} ↗</a></li>' for l in j["links"])
    body = page_head("Join us", "Come look at atoms with us", j["lede"]) + f"""
<section class="section section-tight">
  <div class="frame join-layout">
    <div>
      <h2 class="eyebrow">{esc(j['challenges_title'])}</h2>
      <ol class="challenges">{challenges}</ol>
      <div class="prose"><p>{esc(j['fit'])}</p></div>
      <h2 class="eyebrow">Open positions</h2>
      <div class="openings">{openings}</div>
      <h2 class="eyebrow">Helpful links</h2>
      <ul class="plain-links">{links}</ul>
    </div>
    <aside class="contact-card">
      <p class="label">Apply</p>
      <p class="contact-big">Send your CV to Prof. Yang</p>
      <p><a class="btn btn-solid" href="mailto:{esc(c['email'])}">{esc(c['email'])}</a></p>
      <p class="contact-small">{esc(c['office'])}<br>{esc(SITE['institution'])}<br>{esc(c['address'])}</p>
      <p class="contact-small"><a href="{ctx.href('Team/')}">Meet the team →</a><br><a href="{ctx.href('Research/')}">What we work on →</a></p>
    </aside>
  </div>
</section>"""
    return layout(ctx, path="Join-us/", page_id="Join-us/", title="Join us",
                  description="Ph.D. and undergraduate research openings in the (EM)² Lab at Penn State.", body=body)


def build_teaching(ctx):
    t = PAGES["teaching"]
    courses = []
    for c in t["courses"]:
        name = f'<a href="{esc(c["url"])}">{esc(c["name"])}</a>' if c.get("url") else esc(c["name"])
        terms = "".join(f"<li>{esc(x)}</li>" for x in c.get("terms", []))
        desc = ""
        if c.get("description"):
            desc = '<div class="prose">' + "".join(f"<p>{esc(x)}</p>" for x in c["description"]) + "</div>"
        courses.append(f"""<article class="course">
  <p class="label">{esc(c['code'])} · {esc(c.get('level', ''))}</p>
  <h2>{name}</h2>
  <ul class="terms" aria-label="Terms taught">{terms}</ul>
  {desc}
</article>""")
    bt = SITE["beam_time"]
    body = page_head("Teaching", "Courses", t["lede"]) + f"""
<section class="section section-tight">
  <div class="frame teaching-layout">
    <div class="courses">{''.join(courses)}</div>
    <aside><a class="feature" href="{ctx.beam()}">
      <img src="{ctx.img(bt['image'])}" alt="Beam Time! game cover" loading="lazy" decoding="async">
      <span class="feature-text"><span class="label">Learn TEM by playing</span>
      <span class="feature-title">{esc(bt['title'])}</span>
      <span class="dir-text">{esc(bt['text'])}</span>
      <span class="more">Play Beam Time ▸</span></span>
    </a></aside>
  </div>
</section>"""
    return layout(ctx, path="Teaching/", page_id="Teaching/", title="Teaching",
                  description="Courses taught by Prof. Yang Yang at Penn State, including Introduction to Transmission Electron Microscopy.", body=body)


def build_404(ctx):
    body = page_head("404", "This page is outside the field of view",
                     "The address may have changed in the redesign. Try one of these instead.") + f"""
<section class="section section-tight"><div class="frame"><p class="cta">
  <a class="btn btn-solid" href="{ctx.href()}">Home</a>
  <a class="btn" href="{ctx.href('Research/')}">Research</a>
  <a class="btn" href="{ctx.href('Publication/')}">Publications</a>
  <a class="btn" href="{ctx.href('Team/')}">Team</a>
</p></div></section>"""
    return layout(ctx, path="404.html", page_id="404", title="Page not found", description="Page not found.", body=body)


def redirect_html(target, label):
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Moved · (EM)² Lab</title>
<meta http-equiv="refresh" content="0; url={target}">
<link rel="canonical" href="{SITE['url']}/Research/">
<meta name="robots" content="noindex">
<style>body{{background:#080a0e;color:#ece8df;font:16px/1.6 system-ui,sans-serif;padding:3rem}}a{{color:#f5a524}}</style>
</head><body><p>This page is now part of <a href="{target}">{label}</a>.</p></body></html>
"""


# ----------------------------------------------------------------- write
def write(rel_path, text):
    path = OUT / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as output:
        output.write(text)
    return rel_path


def main():
    validate()
    if "--check" in sys.argv:
        print(f"Data OK: {len(PUBS)} publications, {len(NEWS)} news items.")
        return
    builders = {"": build_home, "Research/": build_research, "Facilities/": build_facilities, "film/": build_film, "Publication/": build_publications, "Team/": build_team,
                "News/": build_news, "Join-us/": build_join, "Teaching/": build_teaching}
    written = []
    if PREVIEW:
        for target, build in builders.items():
            written.append(write(PREVIEW_PAGES[target], build(Ctx(0))))
        shutil.copy(ROOT / "film" / "interactive.html", OUT / "film-interactive.html")
        for folder in ("assets/css", "assets/js", "assets/fonts"):
            shutil.copytree(ROOT / folder, OUT / folder, dirs_exist_ok=True)
        shutil.copy(ROOT / "_build" / "preview-nav.js", OUT / "assets/js/preview-nav.js")
        used = set()                       # copy only the images the pages actually reference
        for name in written:
            used.update(re.findall(r'"((?:assets/img|beam-time/assets/img)/[^"?#]+)"', (OUT / name).read_text(encoding="utf-8")))
        for rel_path in sorted(used):
            (OUT / rel_path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel_path, OUT / rel_path)
        print(f"Preview: {len(written)} pages and {len(used)} images in {OUT}")
        return
    for target, build in builders.items():
        written.append(write(f"{target}index.html", build(Ctx(1 if target else 0))))
    written.append(write("404.html", build_404(Ctx(0, absolute=True))))
    for old, anchor in RESEARCH["legacy_redirects"].items():
        written.append(write(f"{old}/index.html", redirect_html(f"../Research/#{anchor}", "the Research page")))
    today = datetime.date.today().isoformat()
    urls = [""] + [t for _, t in NAV] + ["film/", "beam-time/"]
    sitemap = "".join(f"<url><loc>{SITE['url']}/{u}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sitemap}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE['url']}/sitemap.xml\n")
    print(f"Built {len(written)} pages into {OUT}  ({len(PUBS)} publications, {len(NEWS)} news items)")


if __name__ == "__main__":
    main()
