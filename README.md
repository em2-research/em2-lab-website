# (EM)² Lab website

Source for <https://www.em2-lab.com>, the website of the Electron Microscopy for Extreme Materials Research Lab at Penn State.

The site is plain static HTML, CSS and JavaScript. GitHub Pages serves the files exactly as they are in this repository (the empty `.nojekyll` file turns Jekyll off), so what you see locally is what goes live.

## How to update the site

All content lives in a few small JSON files in `_build/data/`. Edit one, rebuild, commit, push.

```bash
python3 _build/build.py          # rebuilds every page (Python 3.8+, no packages to install)
python3 -m http.server 8000      # preview at http://localhost:8000
git add -A && git commit -m "Add new paper" && git push
```

`python3 _build/build.py --check` validates the data without writing anything. If a JSON file has a typo, the script tells you the file, line and column.

| To change | Edit |
| --- | --- |
| Publications | `_build/data/publications.json` |
| News | `_build/data/news.json` |
| Press coverage and journal commentary | `_build/data/press.json` |
| Team members and alumni | `_build/data/people.json` |
| Research areas (text, figures, key papers) | `_build/data/research.json` |
| Journal covers | `_build/data/covers.json` |
| Join us and Teaching text | `_build/data/pages.json` |
| Facilities page (instruments and holders) | `_build/data/facilities.json` |
| Film page text and credits | `film` in `_build/data/pages.json`; the YouTube video ID is `film.youtube_id` (loaded only after Play is clicked), the interactive version `film/interactive.html` |
| Honors and awards, awards to group members, contact details, home page picks | `_build/data/site.json` |
| Research areas used to group publications, and their colours | `_build/data/topics.json` |

Inside any text field you can use `**bold**`, `*italic*` and `[link text](https://...)`.

### Add a publication

Add an entry at the top of `publications.json`. Numbers (`id`) keep counting up.

```json
{
  "id": 66,
  "title": "Title of the paper",
  "url": "https://doi.org/...",
  "authors": "First Author, **Group Member**, Third Author, and **Yang Yang**",
  "journal": "Nature Communications",
  "citation": "17, 1234 (2026)",
  "year": 2026,
  "topics": ["extreme", "methods"],
  "image": "pubs/Name26CoauthorJournal.jpg"
}
```

- `topics`: one or more research-area ids from `topics.json` (`extreme`, `ordering`, `lowdim`, `energy`, `methods`, `sustain`, `quantum`). In the "Research area" view a paper is listed under every area it has, as in the CV's research summary.
- `image` (optional): a file in `assets/img/` (paper figures live in `assets/img/pubs/`), or a full `https://` address. A local file is safer: it cannot disappear when another site changes. To cut a figure out of the paper's PDF, see "Get a figure from a paper PDF" below.
- Press coverage is not entered here. Add it to `press.json` with `"pub": 66` and it shows up as a badge on the paper and on the News page.
- `note` (optional): a short line such as an Editor's Choice mention.
- `cover` (optional): the `id` of an entry in `covers.json`.
- `"status": "preprint"` lists the paper under Preprints.
- `"cite_as": "Sayed Ahmed et al."` overrides the short citation when the surname has two words.

### Add a news item

```json
{ "date": "2026-12-01", "category": "award", "text": "Congratulations to ...!", "images": ["Photo.jpg"] }
```

`category` is one of `award`, `research`, `people`, `event`, `life`. Put the photo in `assets/img/`.

### Add press coverage or an award

`press.json` holds one entry per article, with `section` set to `commentary`, `institutional`, `journalism` or `awards`:

```json
{ "section": "institutional", "title": "Headline of the article", "outlet": "Penn State News", "date": "10 Mar 2026",
  "url": "https://...", "pub": 55, "badge": "Penn State News" }
```

Honors and awards are the `recognition` list in `site.json`. Keep only awards displayed on the website in this file, with `"highlight": true`. Do not store unpublished or hidden awards in the public repository. Awards won by students and postdocs are the `advisee_awards` list in the same file.

### Add or move a team member

Copy an existing entry in `people.json` into the right group. `photo` and the optional `photo_alt` (shown on hover) are files in `assets/img/`. The page uses square thumbnails from `assets/img/site/people/` with the same file name; create one with any image editor (480 × 480 px JPEG), or with Pillow:

```bash
python3 -c "from PIL import Image,ImageOps; ImageOps.fit(Image.open('assets/img/New.jpg').convert('RGB'),(480,480)).save('assets/img/site/people/New.jpg',quality=84)"
```

To move someone to Alumni, cut their entry from its group and paste it into `"alumni"`, then add `"time"` and `"now"` lines.

### Journal order in "Group by: Journal"

`journal_priority` in `site.json` lists the high-impact journals in the order they should appear. Each of them gets its own section at the top, even with a single paper. Journals not on the list follow, those with several papers first, and single papers from other journals are collected under "Other journals and books". Edit the list to change the order or to promote another journal.

### Get a figure from a paper PDF

```
pip install pymupdf pillow                                   # once; build.py itself does not need these
python3 _build/extract_figure.py ~/papers/Name26CoauthorJournal.pdf            # Figure 1
python3 _build/extract_figure.py ~/papers/Name26CoauthorJournal.pdf --fig 3    # another figure
python3 _build/extract_figure.py paper.pdf --page 2 --rect 36,194,560,626      # crop by hand, in PDF points
```

The image is saved as `assets/img/pubs/<pdf name>.jpg`. Look at it before using it: layouts with the caption beside the figure need `--page` and `--rect`. Then set `"image": "pubs/<pdf name>.jpg"` on the paper and rebuild.

### Add a journal cover

Save the cover in `assets/img/covers/`, add an entry to `covers.json` with `"image": "covers/<file>.jpg"`, and set `"cover": "<that id>"` on the paper. If the image cannot load, a styled tile with the journal name shows instead.

## Layout of this repository

```
index.html, Research/, Publication/, Team/, News/, Join-us/, Teaching/, 404.html   generated pages (do not edit by hand)
Extreme-environments/, Extreme-materials/, Modeling/     redirects from the old research sub-pages
_build/build.py        the generator
_build/extract_figure.py   optional helper: cut a figure out of a paper PDF
_build/data/*.json     all content
assets/css/site.css    design
assets/js/             site.js (shared), hero.js (home page scan), pubs.js (publication views)
assets/img/            images; site/ holds images made for this design, pubs/ the paper figures, covers/ the journal covers
assets/fonts/          Newsreader, IBM Plex Sans, IBM Plex Mono (SIL Open Font License)
beam-time/             the Beam Time! game. Independent of everything above; the generator never touches it.
CNAME                  custom domain for GitHub Pages
```

## Notes

- Page addresses are the same as on the previous site (`/Research/`, `/Team/`, `/Publication/`, `/News/`, `/Join-us/`, `/Teaching/`, `/beam-time/`).
- The home page hero is a simulation drawn in the browser for illustration. It is not experimental data, and the page says so.
- Journal covers are stored in `assets/img/covers/`. Cover artwork is copyright of the publisher or artist as credited next to each cover.
- The figures in `assets/img/pubs/` were cut from the published papers (usually Figure 1). They belong to the papers' copyright holders; check the journal's reuse terms for papers that are not open access.

## Hosting and analytics

This is an independent repository for the redesigned lab website, with a fresh Git history and no Beautiful Jekyll dependency. The previous website repository is retained separately for reference.

GitHub Pages publishes the root of `main`; `.nojekyll` serves the static files directly. The production custom domain is `www.em2-lab.com`.

Google Analytics 4 uses the existing public measurement ID `G-KY24T28DEH`. Shared pages send normal page views through `assets/js/analytics.js`; Beam Time retains its separate `beam_time_view` and `beam_time_play` events through `beam-time/analytics.js`. Local and GitHub preview domains do not send analytics.
