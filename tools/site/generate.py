#!/usr/bin/env python3
"""Generate /plenary/ pages: the FY 2026 (HB 4058) budget-interpellation record.

    python3 tools/site/generate.py

Writes into LagingPasulong/public/plenary/:  index.html  and  day-01.html … day-12.html
Reads data/register.json, data/videos.json, data/timecodes.json, data/captions/<id>.json.
"""
import html
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REG = json.loads((ROOT / "data" / "register.json").read_text(encoding="utf-8"))
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
TC_FILE = ROOT / "data" / "timecodes.json"
TC = json.loads(TC_FILE.read_text(encoding="utf-8")) if TC_FILE.exists() else {}
WITH_TC = sum(1 for r in REG if str(r["n"]) in TC)
PART_LETTER = {p["id"]: "abc"[i] for d in VID["days"] for i, p in enumerate(d["parts"])}

SITE = Path(os.environ.get("LAGING_PASULONG") or (ROOT.parent / "LagingPasulong"))
if not (SITE / "public").is_dir():
    SITE = Path.home() / "Documents" / "LagingPasulong"
if not (SITE / "public").is_dir():
    sys.exit("no LagingPasulong site found; set LAGING_PASULONG")
OUTDIR = SITE / "public" / "plenary"
OUTDIR.mkdir(parents=True, exist_ok=True)

CSS = (ROOT / "templates" / "hearing.css").read_text(encoding="utf-8")
SCRIPT = (ROOT / "templates" / "page.html").read_text(encoding="utf-8")
DAYS = VID["days"]
BY_DAY = {d["day"]: d for d in DAYS}

TYPE_SHORT = {
    "Interpellation": "Interpellation",
    "Interpellation (continuation)": "Interpellation (cont.)",
    "Manifestation": "Manifestation",
    "Proposed amendment": "Proposed amendment",
    "Objection": "Objection",
    "Turno en contra speech": "Turno en contra",
    "Viva voce vote": "Viva voce vote",
}

MONTHS = {m: i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1)}


def hhmmss(sec):
    sec = int(sec)
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


def dur_text(sec):
    sec = int(sec)
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h}h{m:02d}m" if h else f"{m}m"


def esc(s):
    return html.escape(s, quote=True)


def yt_link(vid, t):
    return f"https://www.youtube.com/watch?v={vid}&amp;t={int(t)}s"


_BLOCK_CACHE = {}


def _blocks(day):
    if day not in _BLOCK_CACHE:
        _BLOCK_CACHE[day] = blocks_for_day(day)
    return _BLOCK_CACHE[day]


def resolve_anchor(day, part_letter, t):
    """The transcript block that contains t (same part): returns its anchor id."""
    nxt = [b for b in _blocks(day) if b["letter"] == part_letter and b["t"] <= t]
    if not nxt:
        return None
    b = nxt[-1]
    return f"t-{b['letter']}{hhmmss(b['t']).replace(':', '')}"


def chip(n, prefix=""):
    """Timecode chip pair for register row n: transcript anchor + YouTube ▶."""
    tc = TC.get(str(n))
    if not tc:
        return ""
    part_letter, t = tc["part"], tc["t"]
    day = tc["day"]
    part = next((p for p in BY_DAY[day]["parts"] if PART_LETTER[p["id"]] == part_letter), None)
    if part is None:
        return ""
    anchor = resolve_anchor(day, part_letter, t)
    if anchor is None:
        return ""
    return (f'<span class="ts"><a class="tc" href="{prefix}#{anchor}" title="Read this moment in the transcript">'
            f'{hhmmss(t)}</a><a class="yt" href="{yt_link(part["id"], t)}" target="_blank" rel="noopener" '
            f'title="Watch {hhmmss(t)} on YouTube" aria-label="Watch {hhmmss(t)} on YouTube">&#9654;</a></span>')


# ---------- transcript blocks ----------

def part_letter(d, idx):
    return "abc"[idx]


def load_captions(part):
    f = ROOT / "data" / "captions" / f"{part['id']}.json"
    if not f.exists():
        return []
    segs = json.loads(f.read_text(encoding="utf-8"))["segments"]
    for s in segs:
        s["text"] = s["text"].replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
    return segs


def blocks_for_day(day):
    """[(letter, part, start_sec, end_sec, text)] merged caption blocks in play order."""
    out = []
    for idx, part in enumerate(BY_DAY[day]["parts"]):
        letter = part_letter(day, idx)
        segs = load_captions(part)
        cur = None
        for s in segs:
            if cur and (s["t"] - cur["t_end"] <= 25) and (len(cur["text"]) + len(s["text"]) < 780):
                cur["text"] = cur["text"] + " " + s["text"]
                cur["t_end"] = s["t"]
                cur["n"] += 1
            else:
                if cur:
                    out.append(cur)
                cur = dict(letter=letter, part=part, t=round(s["t"]), t_end=round(s["t"]),
                           text=s["text"], n=1)
        if cur:
            out.append(cur)
    return out


def transcript_block(day):
    blocks = blocks_for_day(day)
    hours = ""
    seen = set()
    for b in blocks:
        h = b["t"] // 3600
        key = (b["letter"], h)
        if key not in seen:
            seen.add(key)
            hours += (f'<a class="tc" href="#t-{b["letter"]}{hhmmss(b["t"]).replace(":", "")}">'
                      f'{b["letter"]}&middot;{h}h</a>')
    body = [f"""<div id="transcript">
<p class="view-note">Automatic speech recognition from the House session video, split into
blocks of roughly two minutes. Names, figures and acronyms are frequently garbled; the
authoritative text is the Journal of the House (quoted in the Notes tab). Check quotes against
the video. A block&rsquo;s timecode opens YouTube at that second of the part it belongs to.</p>
<div class="search"><button type="button" class="back" id="back">&larr; Back to notes</button>
  <label class="eyebrow" for="q">Find</label>
  <input id="q" type="search" placeholder="Search the transcript, e.g. unprogrammed or flood control" autocomplete="off">
  <span class="count" id="count"></span>
  <div class="hours" aria-label="Jump to hour">{hours}</div></div>
"""]
    for b in blocks:
        anchor = f't-{b["letter"]}{hhmmss(b["t"]).replace(":", "")}'
        body.append(
            f'<section class="seg" id="{anchor}"><div class="when">'
            f'<a class="tc" href="{yt_link(b["part"]["id"], b["t"])}" target="_blank" rel="noopener" '
            f'title="Watch from {hhmmss(b["t"])} on YouTube ({b["part"]["title"]})">{hhmmss(b["t"])}</a>'
            f'<span>{b["part"]["title"]} &middot; to {hhmmss(b["t_end"])}</span></div>'
            f'<div class="txt"><p>{esc(b["text"])}</p></div></section>')
    body.append("</div>")
    return "\n".join(body), len(blocks)


# ---------- shared chrome ----------

HUB_BAR = """<div id="lp-hub-bar" style="all:initial;display:flex;flex-wrap:wrap;align-items:center;gap:4px 18px;box-sizing:border-box;width:100%;padding:9px 16px;background:#5b7ebf;color:#fff;font:600 14px/1.4 Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif">
<a href="/plenary/" style="all:initial;color:#fff;font:inherit;cursor:pointer;text-decoration:underline;text-underline-offset:3px">&larr; Plenary record</a>
<a href="/" style="all:initial;color:#fff;font:400 14px/1.4 Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;cursor:pointer;opacity:.9">Laging Pasulong</a></div>"""


def head(title, desc):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,600&display=swap">
<style>
{CSS}
</style>
</head>
<body>
{HUB_BAR}
"""


CREDIT = ("Prepared by the Office of ACT Teachers Rep. Antonio L. Tinio, Deputy Minority Leader, "
          "using AI tools.")


def day_title(d):
    """'23 September 2025' style label."""
    return d["date"]  # ISO; formatted below


def long_date(iso):
    y, m, dd = (int(x) for x in iso.split("-"))
    mon = list(MONTHS)[m - 1]
    return f"{dd} {mon} {y}"


# ---------- hub page ----------

def build_hub():
    rows = REG
    n_days = len({r["day_no"] for r in rows})
    # totals
    type_counts = {}
    for r in rows:
        t = TYPE_SHORT.get(r["type"], r["type"])
        type_counts[t] = type_counts.get(t, 0) + 1
    total_vid_sec = sum(p["dur"] for d in DAYS for p in d["parts"])
    n_parts = sum(len(d["parts"]) for d in DAYS)
    with_tc = WITH_TC

    parts = [head(
        "Rep. Tinio on the FY 2026 budget: every floor intervention, with the session video",
        "Every time the Journal of the House records Rep. Antonio L. Tinio taking the floor during "
        "the FY 2026 General Appropriations Bill (HB 4058) deliberations, 23 September to 10 "
        "October 2025, linked to timecodes in the House session video.")]
    parts.append(f"""<div class="wrap">
<header class="top">
  <div class="eyebrow">20th Congress &middot; House of Representatives &middot; Journal No. 15 &middot; First Regular Session</div>
  <h1>Rep. Tinio on the FY 2026 budget: {len(rows)} floor interventions, day by day, with the session video</h1>
  <div class="meta">
    <span><b>HB 4058</b> &middot; FY 2026 General Appropriations Bill</span>
    <span><b>{len(DAYS)}</b> session days, {long_date(DAYS[0]['date'])} &ndash; {long_date(DAYS[-1]['date'])}</span>
    <span><b>{n_parts}</b> session videos, {dur_text(total_vid_sec)} on the official House channel</span>
    <span><b>{len(rows)}</b> Journal entries</span>
  </div>
</header>

<p>This is the record of Rep. Antonio L. Tinio&rsquo;s interpellations on the proposed 2026 national
budget. Every entry below is what the <b>Journal of the House of Representatives</b> (Journal No. 15,
20th Congress, First Regular Session) records him doing on the floor: the section heading, the
Journal&rsquo;s narrative of the exchange, and the page it is on. Each entry carries a timecode chip
&mdash; the first link reads that moment in the transcript, the &#9654; opens the House&rsquo;s own
session video on YouTube at the second he begins.</p>

<p>The Journal is a narrative summary, not a verbatim record. The transcript behind each day&rsquo;s
page is machine speech recognition of the session video. Neither is a substitute for the other: the
Journal gives the official account with its page citation; the video and its transcript show the
words as spoken. Where the two can be reconciled, the timecode points to the moment the Chair
recognises Representative Tinio for that interpellation.</p>

<table class="table-wrap" aria-label="Summary">
<thead><tr><th>Type</th><th class="num">Entries</th></tr></thead>
<tbody>
{''.join(f'<tr><td>{esc(k)}</td><td class="num">{v}</td></tr>' for k, v in sorted(type_counts.items(), key=lambda x: -x[1]))}
</tbody></table>
""")

    # TOC + day sections
    parts.append('<div class="grid">\n<nav class="toc" aria-label="Days"><div class="eyebrow">The twelve days</div><ol>')
    for d in DAYS:
        d_rows = [r for r in rows if r["day_no"] == d["day"]]
        parts.append(f'<li><a href="#day-{d["day"]}">Day {d["day"]} &middot; {long_date(d["date"])} '
                     f'<span class="hstamps">({len(d_rows)})</span></a></li>')
    parts.append('</ol></nav>\n<main>')

    for d in DAYS:
        d_rows = [r for r in rows if r["day_no"] == d["day"]]
        vid_links = " &middot; ".join(
            f'<a href="{yt_link(p["id"], 0)}" target="_blank" rel="noopener">{p["title"]} ({dur_text(p["dur"])})</a>'
            for p in d["parts"])
        parts.append(f'\n<h2 id="day-{d["day"]}">Day {d["day"]} &mdash; {long_date(d["date"])}</h2>')
        parts.append(f'<p class="meta">Journal No. 15, pp. {min([r["page_start"] for r in d_rows], default=0)}'
                     f'&ndash;{max([r["page_end"] for r in d_rows], default=0) if d_rows else ""} &middot; '
                     f'{len(d_rows)} entr{"y" if len(d_rows) == 1 else "ies"} &middot; '
                     f'video: {vid_links} &middot; <a href="/plenary/day-{d["day"]:02d}.html">day page &amp; transcript</a></p>')
        if not d_rows:
            parts.append('<p><i>The Journal records no Tinio heading on this session day.</i></p>')
            continue
        parts.append('<ul class="reg">')
        for r in d_rows:
            chap = chip(r["n"], f'day-{d["day"]:02d}.html')
            label = TYPE_SHORT.get(r["type"], r["type"])
            excerpt = r["text"]
            if len(excerpt) > 340:
                excerpt = excerpt[:340].rsplit(" ", 1)[0] + " …"
            parts.append(
                f'<li id="e-{r["n"]}"><b>{r["n"]}. {esc(label)}</b> '
                f'<span class="eyebrow">p. {r["page_start"]}'
                + (f'&ndash;{r["page_end"]}' if r["page_end"] != r["page_start"] else "") + '</span> '
                f'{chap}<br>{esc(excerpt)} '
                f'<a href="/plenary/day-{d["day"]:02d}.html#e-{r["n"]}">full entry</a></li>')
        parts.append('</ul>')

    parts.append(f"""
<h2 id="how-to-read">How to read this page</h2>
<ul>
<li><b>What is counted.</b> One entry per ALL-CAPS Journal heading naming Representative Tinio
&mdash; <i>Interpellation</i>, <i>(Continuation)</i> where the Journal splits a session&rsquo;s
interpellation across pages or interruptions, <i>Proposed amendment</i>, <i>Objection</i>,
<i>Viva voce voting</i>, <i>Manifestation</i>, <i>Turno en contra speech</i>. {len(rows)} entries
across {n_days} of the {len(DAYS)} session days. Roll calls, certifications, and mere mentions of
his name are not entries.</li>
<li><b>Timecodes.</b> {WITH_TC} of {len(rows)} entries carry a timecode: the moment the Chair
recognises Representative Tinio for that interpellation (or, for the amendments, recognises him
for his individual amendment), located in the transcript and checked against the Journal&rsquo;s
account of the exchange. The {len(rows) - WITH_TC} <i>(continuation)</i> entries carry none &mdash; they resume the
interpellation above rather than begin a new one. Where no timecode could be established the
chip is absent rather than guessed.</li>
<li><b>The Journal is the citation.</b> The quoted narrative is verbatim from the Journal, with
running heads stripped; cite it as
<i>Journal of the House of Representatives, 20th Congress, 1st Regular Session, Journal No. 15
(date), p. N.</i></li>
<li><b>The transcript is a machine transcript.</b> Automatic speech recognition of the House
session video. It does not recognise the name &ldquo;Tinio&rdquo; reliably (search the transcript
by subject, not by name) and it drops or garbles figures and acronyms. It is there to let you
listen; the Journal is the official text.</li>
<li><b>What is not here.</b> Journal No. 15 covers twelve session days. On Day 10 (7 October 2025)
the Journal records no Tinio heading. Bills and resolutions authored or co-authored (first-reading
authorship lists) are excluded, as is the sponsor&rsquo;s period of sponsorship and debate by other
members unless the Journal attributes a heading to him.</li>
</ul>

<footer class="credit">
Journal of the House of Representatives, 20th Congress, First Regular Session, Journal No. 15
(23 September &ndash; 10 October 2025). Session videos: the House of Representatives&rsquo;
official YouTube channel (<a href="https://www.youtube.com/@HouseofRepresentativesPH" target="_blank"
rel="noopener">@HouseofRepresentativesPH</a>), &ldquo;20th Congress 1st Regular Session #15
HB No. 4058 FY 2026 General Appropriations Bill&rdquo;, Days 1&ndash;12.
{CREDIT}
</footer>
</main>
</div>
</div>
""")
    (OUTDIR / "index.html").write_text("".join(parts), encoding="utf-8")
    return dict(entries=len(rows), days=n_days, chip=with_tc)


# ---------- day pages ----------

def build_day(d):
    day = d["day"]
    rows = [r for r in REG if r["day_no"] == day]
    # NOTE: computed after we know chip coverage; recomputed properly below
    return _build_day(d, rows)


def _build_day(d, rows):
    day = d["day"]
    tr_html, nblocks = transcript_block(day)
    vid_links = " &middot; ".join(
        f'<a href="{yt_link(p["id"], 0)}" target="_blank" rel="noopener">{p["title"]} ({dur_text(p["dur"])})</a>'
        for p in d["parts"])
    title = (f"Day {day} — {long_date(d['date'])}: Rep. Tinio on the FY 2026 budget")
    parts = [head(title, f"Rep. Antonio L. Tinio's plenary interventions on the FY 2026 General "
                         f"Appropriations Bill, {long_date(d['date'])} — Journal No. 15, with the "
                         f"session video timecodes and transcript.")]
    parts.append(f"""<div class="wrap">
<header class="top">
  <div class="eyebrow">20th Congress &middot; House of Representatives &middot; Journal No. 15 &middot; Day {day} of {len(DAYS)}</div>
  <h1>{long_date(d['date'])}: {len(rows)} entr{"y" if len(rows)==1 else "ies"} by Rep. Tinio on the FY 2026 budget</h1>
  <div class="meta">
    <span><b>HB 4058</b> &middot; FY 2026 General Appropriations Bill</span>
    <span>Journal No. 15 &middot; pp. {min([r['page_start'] for r in rows], default='—')}&ndash;{max([r['page_end'] for r in rows], default='—')}</span>
    <span>Video: {vid_links}</span>
    <span><a href="#transcript">Transcript ({nblocks} blocks)</a></span>
  </div>
</header>
<nav class="tabs" aria-label="Views"><a href="#notes" data-view="notes" aria-current="true">Notes</a><a href="#transcript" data-view="transcript" aria-current="false">Transcript ({nblocks} blocks)</a></nav>
<div id="notes">
  <p class="controls">Click a timestamp to read that moment in the transcript, or &#9654; to watch it on YouTube. The quoted narrative is the Journal&rsquo;s; the transcript is automatic speech recognition.</p>
<div class="grid">
<nav class="toc" aria-label="Entries"><div class="eyebrow">Entries</div><ol>
{''.join(f'<li><a href="#e-{r["n"]}">{r["n"]}. {esc(TYPE_SHORT.get(r["type"], r["type"]))} &middot; p. {r["page_start"]}</a></li>' for r in rows)}
<li><a href="#trust">How far to trust this page</a></li>
</ol></nav>
<main>
""")
    if not rows:
        parts.append('<p><i>The Journal records no Tinio heading on this session day.</i></p>')
    for r in rows:
        label = TYPE_SHORT.get(r["type"], r["type"])
        chap = chip(r["n"])
        parts.append(f"""
<h2 id="e-{r['n']}">{r['n']}. {esc(label)} &mdash; Journal p. {r['page_start']}{'&ndash;' + str(r['page_end']) if r['page_end'] != r['page_start'] else ''}</h2>
<p class="meta">{esc(r['label'])} {('&middot; ' + chap) if chap else ''}</p>
<blockquote>{esc(r['text'])}</blockquote>
<p class="meta"><i>{esc(r['citation'])}</i></p>""")

    parts.append(f"""
<h2 id="trust">How far to trust this page</h2>
<ul>
<li><b>The quoted text is the Journal&rsquo;s, verbatim.</b> It is a narrative summary written by
the Journal&rsquo;s staff, not a transcript of the speech. Running heads and page markers were
stripped; nothing else was changed. Cite it to the Journal page shown under each entry.</li>
<li><b>The transcript is machine speech recognition</b> of the House session video (auto-generated
captions). Names are unreliable &mdash; the transcript rarely spells &ldquo;Tinio&rdquo; correctly
&mdash; and figures and acronyms are dropped or garbled. Search it by subject.</li>
<li><b>Timecodes</b> mark the start of an entry as it appears in the session video
{('(%d of %d entries carry one)' % (sum(1 for r in rows if str(r['n']) in TC), len(rows))) if rows else ''}. A timecode is the moment the
Chair recognises Representative Tinio, located in the transcript and checked against the video part
it falls in; where it could not be established the chip is omitted.</li>
<li><b>The journal is one issue covering twelve session days.</b> Day 10 (7 October 2025) carries no
Tinio heading. Entries marked <i>(continuation)</i> are the Journal&rsquo;s own headings for the
resumed interpellation.</li>
</ul>
<footer class="credit">
Journal of the House of Representatives, 20th Congress, First Regular Session, Journal No. 15
({long_date(d['date'])}). Session video: House of Representatives, YouTube,
{vid_links}. Transcript: {nblocks} blocks, automatic speech recognition.
{CREDIT}
</footer>
</main>
</div>
</div>
{tr_html}
{SCRIPT}""")
    (OUTDIR / f"day-{day:02d}.html").write_text("".join(parts), encoding="utf-8")
    return nblocks


def main():
    hub = build_hub()
    print("hub:", hub)
    for d in DAYS:
        nblocks = build_day(d)
        print(f"day {d['day']:2}: {nblocks} transcript blocks")
    print("wrote", OUTDIR)


if __name__ == "__main__":
    sys.exit(main())
