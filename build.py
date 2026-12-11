#!/usr/bin/env python3
"""Static-site generator for the Ley Lab website.

Assembles src/pages/*.html into build/*.html using src/partials/*.html plus
src/site.json and src/data/*, copies assets, generates one page per team member,
and writes a search index. Python 3 stdlib only; runs offline.

    python3 build.py            # build into build/
    python3 build.py --serve    # build, then serve on :8000

Publications come from src/data/publications.json (python3 update_publications.py)
and citation counts from src/data/citations.json (python3 fetch_citations.py).
The team roster is src/data/team.txt.
"""
import html as _html
import json
import re
import shutil
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "build"
TOKEN = re.compile(r"\{\{\s*(include:)?([a-z_]+)\s*\}\}")
FRONT = re.compile(r"^\s*<!--\s*(.*?)\s*-->\s*\n?", re.S)


def die(msg):
    print(f"build.py: ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- rendering ---
def render(text, ctx, depth=0):
    if depth > 12:
        die("include recursion too deep")

    def sub(m):
        is_include, name = m.group(1), m.group(2)
        if is_include:
            frag = ctx["_inc"].get(name)
            if frag is None:
                p = SRC / "partials" / f"{name}.html"
                if not p.exists():
                    die(f"missing include: {name}")
                frag = p.read_text()
            return render(frag, ctx, depth + 1)
        if name not in ctx:
            die(f"unknown variable {{{{ {name} }}}} (page {ctx.get('page_file', '?')})")
        return str(ctx[name])

    return TOKEN.sub(sub, text)


# ------------------------------------------------------------ computed bits ---
def nav_links(site, active, root=""):
    out = []
    for item in site["nav"]:
        cls = "nav-link active" if item["id"] == active else "nav-link"
        out.append(
            f'<li class="nav-item"><a class="{cls}" href="{root}{item["file"]}">{item["label"]}</a></li>'
        )
    return "\n".join(out)


def profile_links(site):
    out = []
    for s in site["socials"]:
        if s.get("disabled") or not s.get("href"):
            out.append(
                f'<!-- {s["label"]}: add URL in site.json to show this icon -->'
            )
            continue
        href = s["href"].replace("&", "&amp;")
        if s.get("mask"):
            inner = f'<span class="icon-mask icon-mask-{s["mask"]}"></span>'
        else:
            inner = f'<i class="{s["icon"]}"></i>'
        ext = "" if href.startswith("mailto:") else ' target="_blank" rel="noopener"'
        out.append(
            f'<a href="{href}" class="icon-link" title="{s["label"]}"'
            f' aria-label="{s["label"]}"{ext}>{inner}</a>'
        )
    return "\n".join(out)


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def load_team(path):
    """Parse src/data/team.txt -> (members, alumni).

    members: list of dicts {name, title, photo, match, email, scholar, github,
             website, slug, is_pi}
    alumni:  list of dicts {name, years, position, link, group}
    """
    members, alumni, section, group = [], [], "members", ""
    if not path.exists():
        return members, alumni
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip() if raw.strip().startswith("#") else raw.strip()
        if not line:
            continue
        if line.upper().startswith("=== ALUMNI"):
            section = "alumni"
            continue
        if section == "alumni" and line.startswith("== ") and line.endswith(" =="):
            group = line[3:-3].strip()
            continue
        parts = [p.strip() for p in line.split("|")]
        if section == "members":
            parts += [""] * (12 - len(parts))
            name, title, photo, match, email, scholar, github, website, orcid, bluesky, cv, linkedin = parts[:12]
            if not name:
                continue
            members.append({
                "name": name, "title": title, "photo": photo or "photo.jpg",
                "match": match, "email": email, "scholar": scholar,
                "github": github, "website": website,
                "orcid": orcid, "bluesky": bluesky, "cv": cv, "linkedin": linkedin,
                "slug": slugify(name), "is_pi": not members,
            })
        else:
            parts += [""] * (5 - len(parts))
            name, years, position, link, role = parts[:5]
            if name:
                alumni.append({"name": name, "years": years,
                               "position": position, "link": link,
                               "role": role, "group": group})
    return members, sort_alumni(alumni)


def sort_alumni(alumni):
    """Within each group: most recent years first (by end year, then start year).
    People with no years go last, in file order. Groups keep their file order."""
    def key(a):
        ys = [int(y) for y in re.findall(r"\d{4}", a["years"])]
        return (0, -ys[-1], -ys[0]) if ys else (1, 0, 0)
    order = list(dict.fromkeys(a["group"] for a in alumni))
    return sorted(alumni, key=lambda a: (order.index(a["group"]),) + key(a))


def _icon_link(href, title, icon, mailto=False, label=None):
    if not href:
        return ""
    if not mailto and not href.startswith(("http://", "https://", "mailto:")):
        return ""
    label_html = f'<span class="icon-link-text">{_html.escape(label, quote=False)}</span>' if label else ""
    ext = "" if href.startswith("mailto:") else ' target="_blank" rel="noopener"'
    return (f'<a href="{href}" class="icon-link" title="{title}" aria-label="{title}"{ext}>'
            f'<i class="{icon}"></i>{label_html}</a>')


def member_links_html(m, labeled=False, bio_href=None, root=""):
    def lab(text):
        return text if labeled else None
    def short(url):
        return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    gh = (f'https://github.com/{m["github"]}' if m["github"] and "/" not in m["github"]
          else m["github"])
    out = [
        _icon_link(f'mailto:{m["email"]}' if m["email"] else "", "Email", "fa-solid fa-envelope",
                   mailto=True, label=lab(m["email"])),
        _icon_link(m["scholar"], "Google Scholar", "ai ai-google-scholar", label=lab("Google Scholar")),
        _icon_link(gh, "GitHub", "fa-brands fa-github", label=lab(short(gh))),
        _icon_link(m["linkedin"], "LinkedIn", "fa-brands fa-linkedin", label=lab("LinkedIn")),
        _icon_link(m["orcid"], "ORCID", "ai ai-orcid", label=lab(short(m["orcid"]))),
        _icon_link(m["bluesky"], "Bluesky", "fa-brands fa-bluesky",
                   label=lab("@" + m["bluesky"].rstrip("/").rsplit("/", 1)[-1])),
        _icon_link(m["website"], "Website", "fa-solid fa-house", label=lab(short(m["website"]))),
    ]
    if m.get("cv"):
        btn = (f'<a href="{root}assets/files/{m["cv"]}" class="cv-btn" target="_blank" rel="noopener">'
               '<i class="fa-solid fa-file-pdf"></i> CV</a>')
        out.insert(0, btn) if labeled else out.append(btn)
    if bio_href:
        out.insert(0, f'<a href="{bio_href}" class="cv-btn"><i class="fa-solid fa-user"></i> Bio</a>')
    return "\n".join(x for x in out if x)


MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def load_news(path):
    """Parse src/data/news.txt -> list of dicts, newest first."""
    items = []
    if not path.exists():
        return items
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        parts += [""] * (6 - len(parts))
        date, headline, text, link, image, credit = parts[:6]
        m = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", date)
        if not m or not headline or (m.group(2) and not 1 <= int(m.group(2)) <= 12):
            die(f"news.txt: bad line (need 'YYYY[-MM[-DD]] | headline | ...'): {line}")
        y, mo, d = int(m.group(1)), m.group(2), m.group(3)
        if d:
            label = f"{MONTHS[int(mo) - 1]} {int(d)}, {y}"
        elif mo:
            label = f"{MONTHS[int(mo) - 1]} {y}"
        else:
            label = str(y)
        items.append({"sort": date + "-00" * (3 - date.count("-") - 1), "year": y,
                      "label": label, "headline": headline, "text": text,
                      "link": link, "image": image, "credit": credit})
    items.sort(key=lambda i: i["sort"], reverse=True)
    return items


def news_feed(items):
    if not items:
        return '<p class="pub-empty">News coming soon.</p>'
    sections, order = {}, []
    for n in items:
        if n["year"] not in sections:
            sections[n["year"]] = []; order.append(n["year"])
        files = [f.strip() for f in n["image"].split(";") if f.strip()]
        imgs = "".join(
            f'<img src="assets/img/news/{f}?v={img_v("news/" + f)}" class="news-photo" alt="" loading="lazy">'
            for f in files)
        if len(files) > 2:
            img = f'<div class="news-photos news-carousel" data-carousel><div class="carousel-track">{imgs}</div></div>'
        else:
            img = f'<div class="news-photos">{imgs}</div>' if files else ""
        text = f'<p class="news-text">{_html.escape(n["text"], quote=False)}</p>' if n["text"] else ""
        credit = f'<p class="news-credit">{_html.escape(n["credit"], quote=False)}</p>' if n.get("credit") else ""
        link = (f'<p class="news-link"><a href="{_html.escape(n["link"], quote=True)}" target="_blank" rel="noopener">'
                f'Read more &rarr;</a></p>' if n["link"] else "")
        sections[n["year"]].append(
            '<article class="news-post">\n'
            f'{img}<div class="news-body">\n<p class="news-when">{n["label"]}</p>\n'
            f'<h4 class="news-title">{_html.escape(n["headline"], quote=False)}</h4>\n{text}{credit}{link}\n</div>\n</article>'
        )
    # year tabs: plain jump links without JavaScript; site.js turns them into a filter
    tabs = ['<a class="news-tab active" href="news.html" data-year="all">All</a>'] + [
        f'<a class="news-tab" href="#year-{y}" data-year="{y}">{y}</a>' for y in order]
    nav = ('<div class="news-tabs-wrap">\n'
           '<button type="button" class="news-tabs-arrow prev" aria-label="Show more recent years" hidden>&lsaquo;</button>\n'
           '<nav class="news-tabs" data-news-tabs aria-label="Show news from one year">\n'
           + "\n".join(tabs) + '\n</nav>\n'
           '<button type="button" class="news-tabs-arrow next" aria-label="Show earlier years" hidden>&rsaquo;</button>\n'
           '</div>\n')
    blocks = []
    for k, y in enumerate(order):
        blocks.append(
            f'<section class="news-section" id="year-{y}" data-year="{y}">\n'
            f'<h3 class="news-year dot-{k % 4}">{y}</h3>\n' + "\n".join(sections[y]) + '\n</section>')
    return nav + '<div class="section-card">\n' + "\n".join(blocks) + '\n</div>'


def load_bios(path):
    """src/data/bios.txt -> (bios, titles): name -> [paragraphs]."""
    bios, titles = {}, {}
    if path.exists():
        for ln in path.read_text().splitlines():
            if not ln.strip() or ln.lstrip().startswith("#") or "|" not in ln:
                continue
            k, v = ln.split("|", 1)
            k, dest = k.strip(), bios
            if k.lower().startswith("titles:"):
                k, dest = k[7:].strip(), titles
            dest[k] = [x.strip() for x in v.split(" || ") if x.strip()]
    return bios, titles


def bio_paras(paras):
    # *text* in bios.txt renders as italics (e.g. gene names: *DNMT3A*).
    def fmt(x):
        s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", _html.escape(x, quote=False))
        # <a href="https://...">text</a> written in bios.txt becomes a real link (http/https only)
        return re.sub(r'&lt;a href="(https?://[^"<>&\s]+)"&gt;(.*?)&lt;/a&gt;',
                      r'<a href="\1" target="_blank" rel="noopener">\2</a>', s)
    return "\n".join(f'<p class="member-bio">{fmt(x)}</p>' for x in paras)


def title_lines(paras):
    return "".join(f'<p class="member-affil">{_html.escape(x, quote=False)}</p>' for x in paras)


SENIORITY = [  # (rank, title keywords); first match wins, lower rank = more senior
    (0, ("professor",)),
    (1, ("instructor",)),
    (2, ("fellow", "postdoc")),
    (3, ("manager", "supervisor")),
    (4, ("phd candidate", "phd student")),
    (5, ("technician", "coordinator")),
    (6, ("medical student",)),
    (7, ("undergraduate",)),
]


def seniority_key(m):
    """Team page order: by role seniority, then alphabetical by last name."""
    t = m["title"].lower()
    rank = next((r for r, kws in SENIORITY if any(k in t for k in kws)), len(SENIORITY))
    parts = m["name"].split(",")[0].split()
    return (rank, parts[-1].lower() if parts else "", m["name"].lower())


def team_grid(members, bios=None, titles=None):
    bios, titles = bios or {}, titles or {}
    if not members:
        return '<p>Team roster coming soon.</p>'
    pi = members[0]
    cards = []
    for m in sorted(members[1:], key=seniority_key):
        photo = f'<img src="assets/img/{m["photo"]}?v={img_v(m["photo"])}" class="team-photo" alt="{m["name"]}" loading="lazy">'
        head = (f'{photo}<h4 class="team-name">{m["name"]}</h4>'
                f'<p class="team-info">{m["title"]}</p>')
        # whole card links to the member page; no nested <a> icon links here
        cards.append(f'<a class="team-card" href="team/{m["slug"]}.html">{head}</a>')
    pi_photo = (f'<a class="pi-photo-link" href="team/{pi["slug"]}.html" aria-label="{pi["name"]}: open profile">'
                f'<img src="assets/img/{pi["photo"]}?v={img_v(pi["photo"])}" class="pi-photo" alt="{pi["name"]}" loading="lazy"></a>')
    pi_name = f'<a href="team/{pi["slug"]}.html" class="pi-name-link">{pi["name"]}</a>'
    pi_card = (
        '<div class="section-card">\n<div class="pi-card">\n'
        f'{pi_photo}\n<div>\n<h3 class="pi-name">{pi_name}</h3>\n'
        f'<p style="font-style: italic; color: var(--text-secondary);">{pi["title"]}</p>\n'
        f'{title_lines(titles.get(pi["name"], []))}'
        f'<div class="pi-links labeled">{member_links_html({**pi, "website": ""}, labeled=True, bio_href=f'team/{pi["slug"]}.html' if pi["name"] in bios else None)}</div>\n</div>\n</div>\n'
        + '</div>'
    )
    return f'{pi_card}\n<div class="team-grid">\n' + "\n".join(cards) + '\n</div>'


def img_v(rel):
    """Short content hash for an image under src/assets/img/, used as ?v= so browsers
    re-download a photo whenever the file changes (the filename stays the same)."""
    import hashlib
    p = SRC / "assets" / "img" / rel
    return hashlib.md5(p.read_bytes()).hexdigest()[:8] if p.exists() else "0"


def alumni_box(alumni):
    if not alumni:
        return ""
    def name_cell(a):
        if a.get("link"):
            nm = f'<a href="{a["link"]}" target="_blank" rel="noopener">{a["name"]}</a>'
        else:
            nm = a["name"]
        if a.get("role"):
            nm += f'<br><span class="alumni-role">{a["role"]}</span>'
        return nm
    groups = {}
    for a in alumni:
        groups.setdefault(a.get("group", ""), []).append(a)
    parts = []
    for g, items in groups.items():
        rows = "\n".join(
            f'<tr><td>{name_cell(a)}</td><td>{a["years"]}</td><td>{a["position"]}</td></tr>'
            for a in items
        )
        star = any(a["name"].endswith("*") for a in items)
        tag = ' <span class="alumni-note">(* = MSTP, MD/PhD trainee)</span>' if star else ""
        table = (
            '<table class="alumni-table">\n'
            '<thead><tr><th>Name</th><th>Years</th><th>Current position</th></tr></thead>\n'
            f'<tbody>\n{rows}\n</tbody>\n</table>'
        )
        if g:  # collapsible section, open by default
            parts.append(
                '<details class="alumni-section" open>\n'
                f'<summary class="alumni-group">{g}{tag} <span class="alumni-count">({len(items)})</span></summary>\n'
                f'{table}\n</details>'
            )
        else:
            parts.append(table)
    return (
        '<div class="section-card">\n<h3 style="margin-top: 0;">Lab Alumni</h3>\n'
        '<p class="alumni-contact">Missing from this list, or want to update your information? '
        'Please contact <a href="team/rachel-baits.html">Rachel Baits</a>.</p>\n'
        + "\n".join(parts) + '\n</div>'
    )


def cite_key(e):
    return e["doi"].lower() if e.get("doi") else (f'pmid:{e["pmid"]}' if e.get("pmid") else "")


def _pill(cls, href, label):
    return f'<a class="btn-pill {cls}" href="{href}" target="_blank" rel="noopener">{label}</a>'


KIND_TAG = {"abstract": "Meeting abstract", "other": "Erratum / comment"}


def render_pub(e, cites=None):
    kind = e.get("kind", "publication")
    tag = f'<span class="pub-kind-tag">{KIND_TAG[kind]}</span> ' if kind in KIND_TAG else ""
    parts = []
    if e.get("authors_html"):
        parts.append(e["authors_html"])
    if e.get("journal"):
        parts.append(f'<span class="pub-venue">{e["journal"]}</span>')
    if e.get("year"):
        parts.append(str(e["year"]))
    meta = tag + ". ".join(parts) + ("." if parts else "")

    actions = []
    if e.get("doi"):
        actions.append(_pill("btn-doi", f'https://doi.org/{e["doi"]}', "DOI"))
    elif e.get("link_kind") == "arxiv":
        actions.append(_pill("btn-arxiv", e["url"], "arXiv"))
    if e.get("pmid"):
        actions.append(_pill("btn-pubmed", f'https://pubmed.ncbi.nlm.nih.gov/{e["pmid"]}/', "PubMed"))
    if not actions:
        actions.append(_pill("btn-doi", e["url"], "Link"))

    hit = (cites or {}).get(cite_key(e)) if cites else None
    n_cites = hit["cited_by_count"] if hit and hit.get("cited_by_count") else 0
    if n_cites:
        href = f'https://openalex.org/works/{hit["openalex_id"]}'
        actions.append(f'<a class="pub-cites" href="{href}" target="_blank" '
                       f'rel="noopener">Cited by {n_cites:,}</a>')

    return (
        f'<div class="pub-entry fade-in-section" data-pub-searchable '
        f'data-kind="{e.get("kind", "publication")}" '
        f'data-year="{e["year"]}" data-n="{e["n"]}" data-cites="{n_cites}">\n'
        f'<a class="pub-title" href="{e["url"]}">{e["title"]}</a>\n'
        f'<div class="pub-meta">{meta}</div>\n'
        f'<div class="pub-actions">\n' + "\n".join(actions) + '\n</div>\n</div>'
    )


def recent_publications(pubs, limit=4):
    """Short references (no author list) for the N most recent papers."""
    entries = [e for e in pubs["entries"] if e.get("kind", "publication") == "publication"][:limit]
    if not entries:
        return '<p class="pub-empty">No publications loaded.</p>'
    return "\n".join(
        f'<div class="recent-pub">\n'
        f'<a class="recent-pub-title" href="{e["url"]}">{e["title"]}</a>\n'
        f'<div class="recent-pub-meta"><span class="pub-venue">{e["journal"]}</span>. {e["year"]}.</div>\n'
        f'</div>'
        for e in entries
    )


def pub_stats(pubs, citations=None):
    entries = pubs["entries"]
    n_pub = len([e for e in entries if e.get("kind", "publication") == "publication"])
    bits = [f'<span id="pubCount">{n_pub} publications</span>']
    asof = ''
    totals = (citations or {}).get("totals")
    if totals and totals.get("citations"):
        bits += [f'{totals["citations"]:,} citations',
                 f'h-index {totals["h_index"]}',
                 f'i10-index {totals["i10_index"]}']
        asof = (f'<br><span class="pub-stats-asof">as of {citations.get("as_of", "")} '
                f'({citations.get("source", "")})</span>')
    return '<p class="pub-stats">' + ' &nbsp;&middot;&nbsp; '.join(bits) + asof + '</p>'


def pub_list_grouped(entries, cites):
    """Year-grouped list of .pub-entry blocks with <h3 class="pub-year"> headers."""
    if not entries:
        return '<p class="pub-empty">No publications loaded.</p>'
    out, cur_year = [], None
    for e in entries:
        if e["year"] != cur_year:
            cur_year = e["year"]
            out.append(f'<h3 class="pub-year" data-year="{cur_year}">{cur_year or "In press"}</h3>')
        out.append(render_pub(e, cites))
    return "\n".join(out)


def member_pub_controls(entries):
    """Search box + year selector, for anyone with more than one publication."""
    if len(entries) <= 1:
        return ""
    years = sorted({e["year"] for e in entries if e.get("year")}, reverse=True)
    opts = '<option value="">All years</option>' + "".join(
        f'<option value="{y}">{y}</option>' for y in years)
    if any(not e.get("year") for e in entries):
        opts += '<option value="none">In press</option>'
    kinds_present = [(k, label) for k, label in KIND_LABELS
                     if any(e.get("kind", "publication") == k for e in entries)]
    kinds = ""
    if len(kinds_present) > 1:   # both on by default on member pages
        kinds = (
            '<div class="pub-kinds" role="group" aria-label="Publication types">\n'
            + "\n".join(
                f'<button type="button" class="pub-kind-toggle active" data-member-kind="{k}" '
                f'aria-pressed="true">{label}</button>'
                for k, label in kinds_present)
            + '\n</div>\n')
    return kinds + (
        '<div class="member-pub-controls" data-member-pub-controls>\n'
        '<input type="text" class="pub-search" placeholder="Search these publications by title, author, or journal…" '
        'aria-label="Search publications">\n'
        f'<select class="pub-year-select" aria-label="Filter by year">{opts}</select>\n</div>\n'
        '<p class="pub-count" data-member-pub-count></p>\n')


KIND_LABELS = [("publication", "Publications"), ("abstract", "Abstracts"), ("other", "Other")]


def publications_block(pubs, citations=None):
    entries = pubs["entries"]
    cites = (citations or {}).get("by_id", {})

    kinds = (
        '<div class="pub-kinds" role="group" aria-label="Publication types">\n'
        + "\n".join(
            f'<button type="button" class="pub-kind-toggle{" active" if k == "publication" else ""}" '
            f'data-kind="{k}" aria-pressed="{"true" if k == "publication" else "false"}">{label}</button>'
            for k, label in KIND_LABELS
        )
        + '\n</div>\n'
    )
    search = ('<input type="text" class="pub-search" id="pubSearch" '
              'placeholder="Filter by title, author, journal, or year…" '
              'aria-label="Filter publications">\n')
    body = pub_list_grouped(entries, cites)
    return kinds + search + f'<div class="pub-list" id="pubList">\n{body}\n</div>'


# ---------------------------------------------------------------- search ------
class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "head"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self):
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def build_search_index(pages_meta):
    idx = []
    for meta in pages_meta:
        html = (OUT / meta["page_file"]).read_text()
        tx = TextExtractor()
        tx.feed(html)
        idx.append(
            {"title": meta["search_title"], "url": meta["page_file"], "content": tx.text()[:4000]}
        )
    (OUT / "assets" / "search.json").write_text(json.dumps(idx, ensure_ascii=False))


# ---------------------------------------------------------------- favicon -----
def favicon_dots(color):
    """Tab icon: the three red circles at the far left of the Ley Lab logo (two
    filled CpG dots and a ring with a dot inside). Geometry is from the slide
    master's logo group (EMU units), scaled to fill a 64x64 icon."""
    x0, y0, w, h = 411480, 6563106, 160020, 205740     # bounding box of the three
    k = 56 / h
    tx, ty = (64 - w * k) / 2, 4

    def c(x, y, d):
        r = d / 2
        return f'cx="{(x + r - x0) * k + tx:.2f}" cy="{(y + r - y0) * k + ty:.2f}" r="{r * k:.2f}"'
    sw = f"{9525 * k:.2f}"
    return (
        f'<circle {c(411480, 6631686, 68580)} fill="{color}"/>'
        f'<circle {c(502920, 6563106, 68580)} fill="{color}"/>'
        f'<circle {c(502920, 6700266, 68580)} fill="none" stroke="{color}" stroke-width="{sw}"/>'
        f'<circle {c(521437, 6718783, 31547)} fill="{color}"/>'
    )


def write_favicon(site):
    """Standalone favicon.svg for the browser tab: the three red circles from the
    logo, on a transparent background so it works in light and dark tab bars."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'{favicon_dots(site["accent"])}</svg>'
    )
    (OUT / "favicon.svg").write_text(svg)


def brand_icon_svg(site):
    """Inline SVG for the navbar brand: the Ley Lab fish-plot logo, converted from
    the slide theme (src/partials/brand_mark.svg). Inline so it can use the
    --logo-red / --logo-navy custom properties and follow the light/dark toggle."""
    return (SRC / "partials" / "brand_mark.svg").read_text()


def footer_mark_svg(site):
    """The large, very faint fish-plot graphic from the slide master (converted to
    src/partials/footer_shadow.svg), shown in the footer's bottom-right corner."""
    return (SRC / "partials" / "footer_shadow.svg").read_text()


# ---------------------------------------------------------------- main --------
def parse_front_matter(raw):
    m = FRONT.match(raw)
    meta = {}
    if m:
        for pair in m.group(1).split("|"):
            if ":" in pair:
                k, v = pair.split(":", 1)
                meta[k.strip()] = v.strip()
        raw = raw[m.end():]
    return meta, raw


def main():
    site = json.loads((SRC / "site.json").read_text())
    members, alumni = load_team(SRC / "data" / "team.txt")

    pub_path = SRC / "data" / "publications.json"
    if pub_path.exists():
        pubs = json.loads(pub_path.read_text())
    else:
        pubs = {"count": 0, "entries": []}
        print("build.py: WARNING: src/data/publications.json missing — run "
              "`python3 update_publications.py` first.", file=sys.stderr)

    cite_path = SRC / "data" / "citations.json"
    if cite_path.exists():
        citations = json.loads(cite_path.read_text())
    else:
        citations = None
        print("build.py: note: src/data/citations.json missing — publications render "
              "without citation counts. Run `python3 fetch_citations.py` to add them.",
              file=sys.stderr)

    # fresh output
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copytree(SRC / "assets", OUT / "assets")

    # cache-busting token for main.css / site.js (they change often; no query
    # string means browsers serve a stale copy after every edit)
    import hashlib
    h = hashlib.sha1()
    for f in ("css/main.css", "js/site.js"):
        h.update((OUT / "assets" / f).read_bytes())
    asset_v = h.hexdigest()[:8]

    write_favicon(site)

    enabled_sameas = [s["href"] for s in site["socials"]
                      if s.get("href") and not s.get("disabled")
                      and not s["href"].startswith("mailto:")]
    jsonld_sameas = (', "sameAs": [' + ", ".join(f'"{u}"' for u in enabled_sameas) + "]") if enabled_sameas else ""

    base_ctx = {
        "root": "",   # path prefix back to the site root ("../" for pages in team/)
        "name": site["name"],
        "short_name": site["short_name"],
        "title": site["title"],
        "institution": site["institution"],
        "email": site["email"],
        "url": site["url"].rstrip("/"),
        "photo": site["photo"],
        "accent": site["accent"],
        "accent_hover": site["accent_hover"],
        "year": str(date.today().year),
        "address_html": "<br>".join(site["address_lines"]),
        "phone": site.get("phone", ""),
        "lab_phone": site.get("lab_phone", ""),
        "fax": site.get("fax", ""),
        "admin_name": site.get("admin_name", ""),
        "admin_email": site.get("admin_email", ""),
        "pi_name": site.get("pi_name", ""),
        "pi_profile": site.get("pi_profile", ""),
        "pub_count": str(len([e for e in pubs["entries"]
                              if e.get("kind", "publication") == "publication"])),
        "jsonld_sameas": jsonld_sameas,
        "asset_v": asset_v,
        "_inc": {
            "navlinks": "",  # placeholder, set per page
            "footer_mark": footer_mark_svg(site),
            "brand_icon": brand_icon_svg(site),
            "profile_links": profile_links(site),
            "publications": publications_block(pubs, citations),
            "pub_stats": pub_stats(pubs, citations),
            "recent_publications": recent_publications(pubs, limit=5),
            "team_grid": team_grid(members, *load_bios(SRC / "data" / "bios.txt")),
            "alumni_box": alumni_box(alumni),
            "news_feed": news_feed(load_news(SRC / "data" / "news.txt")),
        },
    }

    shell = (SRC / "partials" / "_page.html").read_text()
    pages = sorted((SRC / "pages").glob("*.html"))
    if not pages:
        die("no pages in src/pages/")

    pages_meta = []
    active_seen = set()
    for page_path in pages:
        raw = page_path.read_text()
        meta, body_src = parse_front_matter(raw)
        page_file = page_path.name
        active = meta.get("active", "")
        active_seen.add(active)
        page_title = meta.get("title", "")
        desc = meta.get("desc", site["description"])
        is_home = active == "home"

        ctx = dict(base_ctx)
        ctx["_inc"] = dict(base_ctx["_inc"])
        ctx["_inc"]["navlinks"] = nav_links(site, active)
        ctx["page_file"] = page_file
        ctx["page_title"] = page_title
        ctx["page_desc"] = desc
        ctx["active"] = active
        ctx["head_title"] = site["name"] if is_home else f"{page_title} · {site['name']}"
        ctx["og_title"] = site["name"] if is_home else page_title
        ctx["body_class"] = f"page-{active}"

        if is_home:
            body = (
                '<div class="home-grid">\n<div class="home-content">\n'
                + body_src
                + '\n</div>\n<div>\n'
                + render((SRC / "partials" / "sidebar.html").read_text(), ctx, 1)
                + "\n</div>\n</div>"
            )
        else:
            # No page-level fade wrapper: a single element taller than the
            # viewport can never satisfy an IntersectionObserver and would
            # leave the whole page stuck at opacity 0. Instead the top-level
            # card blocks each animate in on scroll (.pub-entry already does).
            body_src = re.sub(
                r'<div class="(section-card|research-card|card-academic)"',
                r'<div class="\1 fade-in-section"',
                body_src,
            )
            body = f'<div class="page-body">\n{body_src}\n</div>'
        ctx["_inc"]["body"] = body

        html = render(shell, ctx)
        stray = TOKEN.search(html)
        if stray:
            die(f"unresolved token {stray.group(0)} in {page_file}")
        (OUT / page_file).write_text(html)
        pages_meta.append({
            "page_file": page_file,
            "search_title": page_title or site["short_name"],
        })

    # asserts
    for item in site["nav"]:
        if item["id"] not in active_seen:
            die(f'nav item "{item["id"]}" has no page with active: {item["id"]}')

    # per-member publication pages (not in nav)
    cites = (citations or {}).get("by_id", {})
    member_tmpl = (SRC / "partials" / "member.html").read_text()
    n_members = 0
    (OUT / "team").mkdir(exist_ok=True)
    bios, titles = load_bios(SRC / "data" / "bios.txt")
    for m in members:
        needle = m["match"].lower()
        mine = [e for e in pubs["entries"]
                if needle and e.get("kind", "publication") in ("publication", "abstract")
                and needle in e.get("authors_plain", "").lower()]
        page_file = f'team/{m["slug"]}.html'
        ctx_root = "../"
        ctx = dict(base_ctx)
        ctx["_inc"] = dict(base_ctx["_inc"])
        ctx["root"] = ctx_root
        ctx["_inc"]["navlinks"] = nav_links(site, "team", ctx_root)
        pubs_body = (pub_list_grouped(mine, cites) if mine
                     else '<p class="pub-empty">No publications found under this name yet.</p>')
        ctx["member_pubs_card"] = (
            '<div class="section-card">\n<h3 style="margin-top: 0;">Publications from the Ley Lab</h3>\n'
            '<p class="member-note">Automatically compiled from the lab\'s publication list by '
            'matching author name; may be incomplete or include name collisions.</p>\n'
            f'{member_pub_controls(mine)}<div data-member-pub-list>\n{pubs_body}\n</div>\n</div>'
            if m["match"] else "")
        ctx["member_bio"] = (
            f'<div class="section-card">\n<h3 style="margin-top: 0;">About</h3>\n'
            f'{bio_paras(bios[m["name"]])}\n</div>' if m["name"] in bios else "")
        ctx["member_affil"] = title_lines(titles.get(m["name"], []))
        ctx["member_name"] = m["name"]
        ctx["member_title"] = m["title"]
        ctx["member_photo"] = f'{m["photo"]}?v={img_v(m["photo"])}'
        ctx["member_links"] = member_links_html(m, labeled=True, root=ctx_root)
        ctx["page_file"] = page_file
        ctx["page_title"] = m["name"]
        ctx["page_desc"] = f'{m["name"]} — {m["title"]}, {site["name"]}.'
        ctx["active"] = "team"
        ctx["head_title"] = f'{m["name"]} · {site["name"]}'
        ctx["og_title"] = m["name"]
        ctx["body_class"] = "page-member"
        body_src = re.sub(r'<div class="(section-card)"', r'<div class="\1 fade-in-section"',
                          render(member_tmpl, ctx, 1))
        ctx["_inc"]["body"] = f'<div class="page-body">\n{body_src}\n</div>'
        html = render(shell, ctx)
        stray = TOKEN.search(html)
        if stray:
            die(f"unresolved token {stray.group(0)} in {page_file}")
        (OUT / page_file).write_text(html)
        pages_meta.append({"page_file": page_file, "search_title": m["name"]})
        n_members += 1

    build_search_index(pages_meta)

    print(f"built {len(pages_meta)} pages -> {OUT}")
    print(f"  publications: {len(pubs['entries'])}  (generated {pubs.get('generated', '?')})")
    print(f"  team: {len(members)} members ({n_members} with pages), {len(alumni)} alumni")

    if "--serve" in sys.argv:
        import functools
        import http.server
        import socketserver

        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
        for port in range(8000, 8011):
            try:
                httpd = socketserver.TCPServer(("", port), handler)
            except OSError:
                continue
            print(f"serving http://localhost:{port}  (Ctrl-C to stop)")
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                print("\nstopped")
            httpd.server_close()
            break
        else:
            die("ports 8000-8010 are all busy — free one with: lsof -ti tcp:8000 | xargs kill")


if __name__ == "__main__":
    main()
