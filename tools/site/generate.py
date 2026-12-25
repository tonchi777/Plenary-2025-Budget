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

CORR_DIR = ROOT / "data" / "captions_corrected"
WIZ_DIR = ROOT / "data" / "wizper_corrected"
GLOSS_FILE = ROOT / "data" / "glossary.json"
GLOSS = json.loads(GLOSS_FILE.read_text(encoding="utf-8")) if GLOSS_FILE.exists() else {"entries": []}
REPORT_FILE = ROOT / "data" / "corrections_report.json"
REPORT = json.loads(REPORT_FILE.read_text(encoding="utf-8")) if REPORT_FILE.exists() else {}
CORR_FILE = ROOT / "data" / "corrections.json"
RULE_COUNT = len(json.loads(CORR_FILE.read_text(encoding="utf-8"))["rules"]) if CORR_FILE.exists() else 0
SUBJ_FILE = ROOT / "data" / "subjects.json"
SUBJECTS = json.loads(SUBJ_FILE.read_text(encoding="utf-8")).get("subjects", {}) if SUBJ_FILE.exists() else {}


def subject(n):
    """Agency or fund interpellated for entry n (short label), or ''."""
    return SUBJECTS.get(str(n), "")


def subject_prefix(n):
    s = subject(n)
    return f"{esc(s)} &mdash; " if s else ""


# ---------- interpellation groups (whole ← parts) ----------
INTERP_FILE = ROOT / "data" / "interpellations.json"
INTERP_DATA = json.loads(INTERP_FILE.read_text(encoding="utf-8")) if INTERP_FILE.exists() else {}
IP_GROUPS = INTERP_DATA.get("interpellations", [])
OTHER_ACTIONS = INTERP_DATA.get("other_floor_actions", [])
PART_OF = {}
for _g in IP_GROUPS:
    for _i, _n in enumerate(_g["n"], 1):
        PART_OF[_n] = {"g": _g, "kind": "ip", "i": _i, "total": len(_g["n"])}
for _g in OTHER_ACTIONS:
    for _i, _n in enumerate(_g["n"], 1):
        PART_OF[_n] = {"g": _g, "kind": "act", "i": _i, "total": len(_g["n"])}

THEMES = [
    {"title": "Unprogrammed appropriations",
     "n": [1, 2, 3, 4, 5, 36, 37, 38, 39, 48, 52, 53, 54, 55, 56, 57]},
    {"title": "DPWH flood control", "n": [29, 30, 49]},
]

M1, M2, M3 = "\x01", "\x02", "\x03"


def marked_parts(s):
    """[(kind, a, b)] where kind='plain' (a=text), kind='fix' (a=asr original, b=corrected)."""
    import re as _re
    out = []
    for piece in _re.split(r"(\x01.*?\x02.*?\x03)", s, flags=_re.S):
        if not piece:
            continue
        if piece.startswith(M1) and piece.endswith(M3):
            body = piece[1:-1]
            orig, new = body.split(M2, 1)
            out.append(("fix", orig, new))
        else:
            out.append(("plain", piece, None))
    return out


def render_marked(s):
    """HTML for a marked text: corrected spans get a dotted underline + ASR-original tooltip."""
    out = []
    for kind, a, b in marked_parts(s):
        if kind == "plain":
            out.append(esc(a))
        else:
            out.append(f'<span class="fix" title="ASR caption: {esc(a)}">{esc(b)}</span>')
    return "".join(out)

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
    # The Journal's own '(Continuation)' wording is kept verbatim in each entry's heading label
    # and in data/register.json; in display a continuation is simply a later part of the
    # interpellation, so it carries no separate type label.
    "Interpellation (continuation)": "Interpellation",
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
    subj = SUBJECTS.get(str(n))
    what = f" — {esc(subj)}" if subj else ""
    return (f'<span class="ts"><a class="tc" href="{prefix}#{anchor}" '
            f'title="Read entry {n}{what} in the transcript" aria-label="Read entry {n}{what} in the transcript">'
            f'{hhmmss(t)}</a><a class="yt" href="{yt_link(part["id"], t)}" target="_blank" rel="noopener" '
            f'title="Watch entry {n}{what} on YouTube ({hhmmss(t)})" '
            f'aria-label="Watch entry {n}{what} on YouTube">&#9654;</a></span>')


# ---------- transcript blocks ----------

def part_letter(d, idx):
    return "abc"[idx]


def load_captions(part):
    f = CORR_DIR / f"{part['id']}.json"
    if not f.exists():
        f = ROOT / "data" / "captions" / f"{part['id']}.json"
    if not f.exists():
        return []
    segs = json.loads(f.read_text(encoding="utf-8"))["segments"]
    for s in segs:
        s["text"] = s["text"].replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
    return segs


def load_wiz_windows(part):
    """Corrected Wizper windows for this video part: [{start, end, chunks:[{t,t_end,text}]}]."""
    if not WIZ_DIR.is_dir():
        return []
    out = []
    for f in sorted(WIZ_DIR.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("part_id") != part["id"] or not d.get("chunks"):
            continue
        out.append({"start": d["start"], "end": d["end"], "chunks": d["chunks"]})
    return out


def blocks_for_day(day):
    """[(letter, part, start_sec, end_sec, text, src)] blocks in play order.

    Inside a Wizper window (the timecoded Tinio interventions) the text is the corrected
    Whisper transcript; elsewhere it is the corrected YouTube auto-caption, merged as before.
    """
    out = []
    for idx, part in enumerate(BY_DAY[day]["parts"]):
        letter = part_letter(day, idx)
        segs = load_captions(part)
        wins = load_wiz_windows(part)

        def in_win(t):
            return any(w["start"] <= t < w["end"] for w in wins)

        cur = None
        for s in segs:
            if in_win(s["t"]):
                continue
            if cur and (s["t"] - cur["t_end"] <= 25) and (len(cur["text"]) + len(s["text"]) < 780):
                cur["text"] = cur["text"] + " " + s["text"]
                cur["t_end"] = s["t"]
                cur["n"] += 1
            else:
                if cur:
                    out.append(cur)
                cur = dict(letter=letter, part=part, t=round(s["t"]), t_end=round(s["t"]),
                           text=s["text"], n=1, src="cc")
        if cur:
            out.append(cur)
        for w in wins:
            for c in w["chunks"]:
                if not c.get("text"):
                    continue
                out.append(dict(letter=letter, part=part, t=round(c["t"]), t_end=round(c["t_end"]),
                                text=c["text"], n=1, src="wizper"))
    out.sort(key=lambda b: (b["letter"], b["t"]))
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
<p class="view-note">Machine transcript of the House session video. Inside the timecoded intervention
windows the text is from Whisper (fal Wizper) transcription; the rest is the YouTube
auto-caption, whose lines are merged into blocks of roughly two minutes. Names, agencies and
programmes have been editorially corrected against the
<a href="/plenary/glossary.html">glossary</a> &mdash; corrected words are dotted, hover to see the
original ASR text. Figures are not corrected. The authoritative text is the Journal of the
House (quoted in the Notes tab); check quotes against the video. A block&rsquo;s timecode opens
YouTube at that second of the part it belongs to.</p>
<div class="search"><button type="button" class="back" id="back">&larr; Back to notes</button>
  <label class="eyebrow" for="q">Find</label>
  <input id="q" type="search" placeholder="Search the transcript, e.g. unprogrammed or flood control" autocomplete="off">
  <span class="count" id="count"></span>
  <div class="hours" aria-label="Jump to hour">{hours}</div></div>
"""]
    for b in blocks:
        anchor = f't-{b["letter"]}{hhmmss(b["t"]).replace(":", "")}'
        src_tag = ' <span class="src wiz">Whisper</span>' if b.get("src") == "wizper" else ""
        body.append(
            f'<section class="seg" id="{anchor}"><div class="when">'
            f'<a class="tc" href="{yt_link(b["part"]["id"], b["t"])}" target="_blank" rel="noopener" '
            f'title="Watch from {hhmmss(b["t"])} on YouTube ({b["part"]["title"]})">{hhmmss(b["t"])}</a>'
            f'<span>{b["part"]["title"]} &middot; to {hhmmss(b["t_end"])}</span>{src_tag}</div>'
            f'<div class="txt"><p>{render_marked(b["text"])}</p></div></section>')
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
    n_cont = sum(1 for r in rows if "continuation" in r["type"])
    n_interp_head = sum(1 for r in rows if r["type"] == "Interpellation")
    n_other_head = len(rows) - n_interp_head - n_cont
    type_counts = {}
    for r in rows:
        if "continuation" in r["type"]:
            continue  # counted in the note under the table, not as a separate type
        t = TYPE_SHORT.get(r["type"], r["type"])
        type_counts[t] = type_counts.get(t, 0) + 1
    total_vid_sec = sum(p["dur"] for d in DAYS for p in d["parts"])
    n_parts = sum(len(d["parts"]) for d in DAYS)
    with_tc = WITH_TC

    parts = [head(
        f"Rep. Tinio on the FY 2026 budget: {len(IP_GROUPS)} interpellations, "
        f"{len(rows)} Journal entries, with the session video",
        "Every time the Journal of the House records Rep. Antonio L. Tinio taking the floor during "
        "the FY 2026 General Appropriations Bill (HB 4058) deliberations, 23 September to 10 "
        "October 2025, linked to timecodes in the House session video.")]
    parts.append(f"""<div class="wrap">
<header class="top">
  <div class="eyebrow">20th Congress &middot; House of Representatives &middot; Journal No. 15 &middot; First Regular Session</div>
  <h1>Rep. Tinio on the FY 2026 budget: {len(IP_GROUPS)} interpellations, {len(rows)} Journal entries, with the session video</h1>
  <div class="meta">
    <span><b>HB 4058</b> &middot; FY 2026 General Appropriations Bill</span>
    <span><b>{len(IP_GROUPS)}</b> interpellations</span>
    <span><b>{len(rows)}</b> Journal entries ({n_interp_head} interpellations + {n_cont} continuation headings + {n_other_head} other headings)</span>
    <span><b>{len(DAYS)}</b> session days, {long_date(DAYS[0]['date'])} &ndash; {long_date(DAYS[-1]['date'])}</span>
    <span><b>{n_parts}</b> session videos, {dur_text(total_vid_sec)} on the official House channel</span>
    <span><a href="/plenary/glossary.html">Glossary of names and terms</a></span>
  </div>
</header>

<p>This is the record of Rep. Antonio L. Tinio&rsquo;s interpellations on the proposed 2026 national
budget. Every entry below is what the <b>Journal of the House of Representatives</b> (Journal No. 15,
20th Congress, First Regular Session) records him doing on the floor: the section heading, the
Journal&rsquo;s narrative of the exchange, and the page it is on. On the <b>agency or fund
interpellated</b>, the Journal&rsquo;s {n_interp_head} interpellation headings and {n_cont}
<i>(Continuation)</i> headings consolidate into <b>{len(IP_GROUPS)}
interpellations</b> &mdash; one continuous exchange on one agency or fund, its topics shown as
parts &mdash; plus <b>{len(OTHER_ACTIONS)} other floor actions</b> from the remaining
{n_other_head} headings (a manifestation, a turno en contra and the period of amendments on
unprogrammed appropriations, {n_other_head - 2} headings). Each entry carries a timecode chip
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
<p class="note" id="continuations"><b>Note on continuations.</b> The Journal prints {n_cont} of its
{len(rows)} headings as <i>INTERPELLATION OF REPRESENTATIVE TINIO (Continuation)</i> &mdash; the
same interpellation resumed after an interruption or a page break, not a separate kind of floor
action. The table therefore counts only the {n_interp_head} headings the Journal prints as
<i>Interpellation</i>: {n_interp_head} interpellation + {n_other_head} other headings +
{n_cont} continuation headings = {len(rows)} entries. On this page the continuations appear as the
later parts of their interpellation (<a href="#interpellations">see the interpellations list below</a>).</p>
""")

    # --- The interpellations: the whole and its parts ---
    by_n = {r["n"]: r for r in rows}
    parts.append(
        '<h2 id="interpellations">The interpellations: the whole and its parts</h2>\n'
        f'<p class="note">Consolidated by the agency or fund interpellated: the Journal&rsquo;s '
        f'{n_interp_head} interpellation headings and {n_cont} <i>(Continuation)</i> headings '
        f'are <b>{len(IP_GROUPS)} '
        'interpellations</b>, each listed here with its parts (the Journal&rsquo;s separate '
        'headings, by topic). The other floor headings are below the list. The '
        '<a href="#day-1">day-by-day record</a> keeps all '
        f'{len(rows)} Journal entries in order.</p>\n<div class="iplist">')
    for g in IP_GROUPS + OTHER_ACTIONS:
        is_act = g in OTHER_ACTIONS
        day = g["day"]
        d = BY_DAY[day]
        ns = g["n"]
        pp = sorted({by_n[n]["page_start"] for n in ns})
        pspan = f'p.&nbsp;{pp[0]}' if len(pp) == 1 else f'pp.&nbsp;{pp[0]}&ndash;{pp[-1]}'
        h3 = g["title"]
        if is_act:
            h3 = f'{g["title"]}'
        sponsor = (f' &middot; {esc(g["sponsor"])}' if g.get("sponsor") else "")
        cnt = f'{len(ns)} part' + ('' if len(ns) == 1 else 's')
        parts.append(
            f'<article class="ip{" act" if is_act else ""}" id="ip-{esc(g["id"])}">'
            f'<div class="eyebrow">Day {day} &middot; {long_date(d["date"])}'
            f'{" &middot; " + esc(g.get("type", "")) if is_act else ""}</div>'
            f'<h3>{esc(h3)}</h3>'
            f'<p class="ip-meta">{cnt} &middot; Journal {pspan}{sponsor}</p>'
            f'<ol class="parts">')
        for i, n in enumerate(ns, 1):
            r = by_n[n]
            topic = subject(n) or TYPE_SHORT.get(r["type"], r["type"])
            chap = chip(n, f'day-{day:02d}.html')
            parts.append(
                f'<li><span class="pnum">{i}</span> <a href="#e-{n}">{esc(topic)}</a> '
                f'<span class="ptype">{esc(TYPE_SHORT.get(r["type"], r["type"]))}</span> {chap}</li>')
        parts.append('</ol></article>')
    parts.append('</div>')

    # cross-session themes (cross-links only, no recount)
    parts.append('<h3 id="themes">Raised in several sessions</h3><ul class="themes">')
    for t in THEMES:
        links = " &middot; ".join(
            f'<a href="#e-{n}" title="{esc(subject(n))}">#{n}</a>' for n in t["n"])
        parts.append(f'<li><b>{esc(t["title"])}</b>: {links}</li>')
    parts.append('</ul>')

    # TOC + day sections
    parts.append('<div class="grid">\n<nav class="toc" aria-label="Days"><div class="eyebrow">The twelve days</div><ol>')
    for d in DAYS:
        d_rows = [r for r in rows if r["day_no"] == d["day"]]
        subs = "; ".join(subject(r["n"]) for r in d_rows if subject(r["n"]))
        parts.append(f'<li><a href="#day-{d["day"]}" title="{esc(subs)}">Day {d["day"]} &middot; {long_date(d["date"])} '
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
                     f'video: {vid_links} &middot; <a href="/plenary/day-{d["day"]:02d}.html" '
                     f'title="Day {d["day"]} page and transcript: {esc("; ".join(subject(r["n"]) for r in d_rows if subject(r["n"])))}">'
                     f'Day {d["day"]} page &amp; transcript</a></p>')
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
            po = PART_OF.get(r["n"])
            partinfo = ""
            if po and po["total"] > 1:
                partinfo = (f'<span class="partof">Part {po["i"]} of {po["total"]} &middot; '
                            f'<a href="#ip-{esc(po["g"]["id"])}">{esc(po["g"]["title"])}</a></span> ')
            parts.append(
                f'<li id="e-{r["n"]}"><b>{r["n"]}. {subject_prefix(r["n"])}{esc(label)}</b> '
                f'<span class="eyebrow">p. {r["page_start"]}'
                + (f'&ndash;{r["page_end"]}' if r["page_end"] != r["page_start"] else "") + '</span> '
                f'{partinfo}{chap}<br>{esc(excerpt)} '
                f'<a href="/plenary/day-{d["day"]:02d}.html#e-{r["n"]}" '
                f'aria-label="Read entry {r["n"]} in full{", " + esc(subject(r["n"])) if subject(r["n"]) else ""}">'
                f'full entry: {esc(subject(r["n"])) if subject(r["n"]) else "day " + str(d["day"])}</a></li>')
        parts.append('</ul>')

    parts.append(f"""
<h2 id="how-to-read">How to read this page</h2>
<ul>
<li><b>What is counted.</b> One entry per ALL-CAPS Journal heading naming Representative Tinio
&mdash; <i>Interpellation</i> (or <i>(Continuation)</i>, the Journal&rsquo;s own heading where it
resumes an interpellation across pages or interruptions; shown as <i>Interpellation</i> here and
kept verbatim in the entry&rsquo;s quoted heading), <i>Proposed amendment</i>, <i>Objection</i>,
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
<li><b>The transcript is a machine transcript.</b> YouTube auto-captions outside the timecoded
intervention windows; Whisper (fal Wizper) transcription inside them. Names and terms are
editorially corrected against the <a href="/plenary/glossary.html">glossary</a> (corrected words
are dotted, hover for the original ASR text); figures are not corrected. Search it by subject,
not by name.</li>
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
    # --- nested TOC by interpellation (whole ← parts) ---
    toc_items = []
    i = 0
    while i < len(rows):
        r0 = rows[i]
        po = PART_OF.get(r0["n"])
        if po and po["kind"] == "ip" and po["i"] == 1 and po["total"] > 1:
            block = rows[i:i + po["total"]]
            if all(b["n"] in po["g"]["n"] for b in block):
                subs_html = "".join(
                    f'<li><a href="#e-{b["n"]}">{b["n"]}. {esc(subject(b["n"]) or TYPE_SHORT.get(b["type"], b["type"]))}'
                    f' &middot; p. {b["page_start"]}</a></li>' for b in block)
                toc_items.append(
                    f'<li><a href="#e-{block[0]["n"]}"><b>{esc(po["g"]["title"])}</b>'
                    f' <span class="hstamps">({len(block)})</span></a>'
                    f'<ol class="sub">{subs_html}</ol></li>')
                i += len(block)
                continue
        toc_items.append(
            f'<li><a href="#e-{r0["n"]}">{r0["n"]}. {subject_prefix(r0["n"])}'
            f'{esc(TYPE_SHORT.get(r0["type"], r0["type"]))} &middot; p. {r0["page_start"]}</a></li>')
        i += 1
    toc_html = "".join(toc_items)
    parts.append(f"""<div class="wrap">
<header class="top">
  <div class="eyebrow">20th Congress &middot; House of Representatives &middot; Journal No. 15 &middot; Day {day} of {len(DAYS)}</div>
  <h1>{long_date(d['date'])}: {len(rows)} entr{"y" if len(rows)==1 else "ies"} by Rep. Tinio on the FY 2026 budget</h1>
  <div class="meta">
    <span><b>HB 4058</b> &middot; FY 2026 General Appropriations Bill</span>
    <span>Journal No. 15 &middot; pp. {min([r['page_start'] for r in rows], default='—')}&ndash;{max([r['page_end'] for r in rows], default='—')}</span>
    <span>Video: {vid_links}</span>
    <span><a href="#transcript">Transcript ({nblocks} blocks)</a></span>
    <span><a href="/plenary/glossary.html">Glossary</a></span>
  </div>
</header>
<nav class="tabs" aria-label="Views"><a href="#notes" data-view="notes" aria-current="true">Notes</a><a href="#transcript" data-view="transcript" aria-current="false">Transcript ({nblocks} blocks)</a></nav>
<div id="notes">
  <p class="controls">Click a timestamp to read that moment in the transcript, or &#9654; to watch it on YouTube. The quoted narrative is the Journal&rsquo;s; the transcript is automatic speech recognition.</p>
<div class="grid">
<nav class="toc" aria-label="Entries"><div class="eyebrow">Entries</div><ol>
{toc_html}
<li><a href="#trust">How far to trust this page</a></li>
</ol></nav>
<main>
""")
    if not rows:
        parts.append('<p><i>The Journal records no Tinio heading on this session day.</i></p>')
    for r in rows:
        label = TYPE_SHORT.get(r["type"], r["type"])
        chap = chip(r["n"])
        po = PART_OF.get(r["n"])
        pline = ""
        if po and po["total"] > 1:
            first = po["g"]["n"][0]
            links = []
            if po["i"] > 1:
                pn = po["g"]["n"][po["i"] - 2]
                links.append(f'<a href="#e-{pn}">&larr; part {po["i"] - 1}</a>')
            if po["i"] < po["total"]:
                nn = po["g"]["n"][po["i"]]
                links.append(f'<a href="#e-{nn}">part {po["i"] + 1} &rarr;</a>')
            pline = (f'<p class="meta partline">Part {po["i"]} of {po["total"]} &middot; '
                     f'<a href="#e-{first}">{esc(po["g"]["title"])}</a>'
                     + ((" &middot; " + " &middot; ".join(links)) if links else "") + '</p>')
        parts.append(f"""
<h2 id="e-{r['n']}">{r['n']}. {subject_prefix(r['n'])}{esc(label)} &mdash; Journal p. {r['page_start']}{'&ndash;' + str(r['page_end']) if r['page_end'] != r['page_start'] else ''}</h2>
{pline}
<p class="meta">{esc(r['label'])} {('&middot; ' + chap) if chap else ''}</p>
<blockquote>{esc(r['text'])}</blockquote>
<p class="meta"><i>{esc(r['citation'])}</i></p>""")

    parts.append(f"""
<h2 id="trust">How far to trust this page</h2>
<ul>
<li><b>The quoted text is the Journal&rsquo;s, verbatim.</b> It is a narrative summary written by
the Journal&rsquo;s staff, not a transcript of the speech. Running heads and page markers were
stripped; nothing else was changed. Cite it to the Journal page shown under each entry.</li>
<li><b>The transcript is a machine transcript.</b> Automatic speech recognition of the House
session video: YouTube auto-captions outside the intervention windows, Whisper (fal Wizper)
inside them, where the auto-caption dropped or mangled whole sentences. Names, agencies and
programmes have been editorially corrected against the <a href="/plenary/glossary.html">glossary</a>
&mdash; corrected words are dotted, hover for the original ASR text; figures and amounts are
never corrected. The Journal remains the official text.</li>
<li><b>Timecodes</b> mark the start of an entry as it appears in the session video
{('(%d of %d entries carry one)' % (sum(1 for r in rows if str(r['n']) in TC), len(rows))) if rows else ''}. A timecode is the moment the
Chair recognises Representative Tinio, located in the transcript and checked against the video part
it falls in; where it could not be established the chip is omitted.</li>
<li><b>The journal is one issue covering twelve session days.</b> Day 10 (7 October 2025) carries no
Tinio heading. The {sum(1 for r in rows if 'continuation' in r['type'])} headings the Journal marks
<i>(continuation)</i> are shown as parts of their interpellation (as on the hub); their Journal
wording is kept under each entry.</li>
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


# ---------- glossary page ----------

TYPE_ORDER = ["body", "agency", "program", "law", "measure", "term", "person"]
TYPE_LABEL = {"body": "Bodies, offices, chambers", "agency": "Agencies and government corporations",
              "program": "Programmes, funds and laws", "law": "Laws and acts",
              "measure": "Measures", "term": "Budget and parliamentary terms",
              "person": "Members and officers of the House"}


def build_glossary():
    entries = GLOSS.get("entries", [])
    rep_c = (REPORT.get("captions") or {}).get("totals") or {}
    rep_w = (REPORT.get("wizper") or {}).get("totals") or {}
    tot = {}
    for k, v in list(rep_c.items()) + list(rep_w.items()):
        tot[k] = tot.get(k, 0) + v
    n_rules = RULE_COUNT or len(tot)
    subs_cc = sum(rep_c.values())
    subs_wz = sum(rep_w.values())
    by_type = {}
    for e in entries:
        by_type.setdefault(e.get("type", "term"), []).append(e)

    p = [head("Glossary — Rep. Tinio on the FY 2026 budget",
              "Canonical names, agencies, programmes, terms and Members used in the record of "
              "Rep. Antonio L. Tinio's plenary interventions on the FY 2026 budget "
              "(HB 4058), with the ASR variants corrected in the transcript.")]
    p.append(f"""<div class="wrap">
<header class="top">
  <div class="eyebrow">20th Congress &middot; House of Representatives &middot; Journal No. 15 &middot; FY 2026 budget (HB 4058)</div>
  <h1>Glossary: the names, agencies, programmes and terms in the transcripts</h1>
  <div class="meta">
    <span><b>{len(entries)}</b> entries</span>
    <span><b>{n_rules}</b> correction rules applied</span>
    <span><b>{subs_cc:,}</b> substitutions in the auto-captions, <b>{subs_wz:,}</b> in the Wizper windows</span>
    <span><a href="/plenary/">Plenary record</a></span>
  </div>
</header>
<p>This glossary is the reference behind the editorial corrections made to the machine
transcripts on the <a href="/plenary/">/plenary/</a> pages. Member names, chamber officers and
the Journal&rsquo;s wording come from the <b>Journal of the House of Representatives</b>, 20th
Congress, First Regular Session, Journal No. 15 (23 September &ndash; 10 October 2025).
Agency, programme and term descriptions are the standard official names, checked against the
budgets discussed in the register&rsquo;s narratives. Each entry lists the ASR variants seen in
the captions where they were observed.</p>

<p class="note"><b>How the transcript was corrected.</b> Two passes. (1) Inside the 44
timecoded intervention windows the transcript is a fresh Whisper transcription (fal
<a href="https://fal.ai/models/fal-ai/wizper" target="_blank" rel="noopener">Wizper</a>,
Whisper large-v3, language <code>tl</code>) because the YouTube auto-caption drops whole
clauses; outside those windows it is the YouTube auto-caption, as before. (2) A deterministic,
context-anchored list of {n_rules} correction rules replaces ASR variants &mdash; a name only
after a title or honorific, a split or misspelling of a known agency or programme. No rule
touches numerals or rephrases anything. On the transcript pages a corrected word is dotted;
hover it to see the ASR original. The untouched ASR text stays in the source data
(<code>data/captions</code>, <code>data/wizper</code>); the corrected copy in
<code>data/captions_corrected</code>, <code>data/wizper_corrected</code>.</p>

<h2 id="corrections">Corrections applied</h2>
<div class="table-wrap"><table aria-label="Corrections">
<thead><tr><th>Rule</th><th>Term</th><th class="num">Auto-captions</th><th class="num">Wizper windows</th></tr></thead>
<tbody>
""")
    by_id = {e["id"]: e for e in entries}
    for rid, n in sorted(tot.items(), key=lambda x: -x[1]):
        term = by_id.get(rid, {}).get("term", rid)
        p.append(f'<tr><td><code>{esc(rid)}</code></td><td>{esc(term)}</td>'
                 f'<td class="num">{rep_c.get(rid, 0):,}</td><td class="num">{rep_w.get(rid, 0):,}</td></tr>')
    p.append("</tbody></table></div>")
    p.append(f'<p class="meta">Counts from <code>data/corrections_report.json</code>; rules in <code>data/corrections.json</code>.</p>')

    for t in TYPE_ORDER:
        group = by_type.get(t)
        if not group:
            continue
        p.append(f'<h2 class="gl-group" id="{t}">{esc(TYPE_LABEL[t])} <span class="eyebrow">({len(group)})</span></h2>')
        for e in sorted(group, key=lambda x: x["term"].lower()):
            al = e.get("aliases") or []
            alias_html = f'<div class="aliases">ASR variants seen: {esc(", ".join(al))}</div>' if al else ""
            note = f'<div class="note">{esc(e["note"])}</div>' if e.get("note") else ""
            srcs = ", ".join(e.get("sources") or [])
            p.append(f'<div class="gl-item" id="g-{esc(e["id"])}"><div class="term">{esc(e["term"])}</div>'
                     f'<div class="exp">{esc(e.get("expansion", ""))}</div>{note}{alias_html}'
                     f'<div class="srcs">Source: {esc(srcs)}</div></div>')
    p.append(f"""
<footer class="credit">
Glossary of the FY 2026 budget interpellations record. Member names and Journal wording:
Journal of the House of Representatives, 20th Congress, First Regular Session, Journal No. 15
(23 September &ndash; 10 October 2025). ASR correction list: <code>data/corrections.json</code>
(generated {esc(GLOSS.get("generated", ""))}).
{CREDIT}
</footer>
</main>
</div>
</div>
</body></html>
""")
    (OUTDIR / "glossary.html").write_text("".join(p), encoding="utf-8")
    return dict(entries=len(entries), rules=n_rules, subs=subs_cc + subs_wz)


def main():
    hub = build_hub()
    print("hub:", hub)
    gl = build_glossary()
    print("glossary:", gl)
    for d in DAYS:
        nblocks = build_day(d)
        print(f"day {d['day']:2}: {nblocks} transcript blocks")
    print("wrote", OUTDIR)


if __name__ == "__main__":
    sys.exit(main())
