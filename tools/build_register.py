#!/usr/bin/env python3
"""Build the FY 2026 budget-deliberation register from Journal No. 15 (20th Congress, 1RS).

Reads the column-aware extraction of Journal-01611-20250923.pdf and writes:
  data/register.json  — one row per Tinio heading occurrence
  data/register.csv
  data/register.md

Every row: date, day_no, n, type, label (verbatim heading), text (Journal narrative, heads
stripped), page_start, page_end, pages, citation, context (the recognition sentence before).
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TXT = ROOT / "source" / "Journal-01611-20250923.txt"
OUT = ROOT / "data"
OUT.mkdir(exist_ok=True)

PAGE_RE = re.compile(r"^\[\[PAGE (\d+)\]\]$")
RUNHEAD_RE = re.compile(
    r"^20\s*th Congress, First Regular Session\s+\w+day,\s+"
    r"(January|February|March|April|May|June|July|August|September|October|November|December) "
    r"\d{1,2}, \d{4}$")
JOURNHEAD_RE = re.compile(r"^JOURNAL NO\.\s*15\b.*$")
PAGENUM_RE = re.compile(r"^\d{1,3}$")
HDR_RE = re.compile(r"^[A-Z][A-Z0-9 ,.'’\-&/()]{5,}$")
CONT_RE = re.compile(r"^[A-Z][A-Z0-9 ,.'’\-&/()]*\s\(Continuation\)$")


def is_header(s):
    return bool(CONT_RE.match(s)) or (bool(HDR_RE.match(s)) and 2 <= len(s.split()) <= 16
                                      and not re.search(r"[a-z]", s))

MONTHS = {m: i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1)}

SESSION_DATES = ["September 23, 2025", "September 24, 2025", "September 25, 2025",
                 "September 26, 2025", "September 29, 2025", "September 30, 2025",
                 "October 1, 2025", "October 2, 2025", "October 6, 2025",
                 "October 7, 2025", "October 8, 2025", "October 10, 2025"]
DAY_NO = {d: i + 1 for i, d in enumerate(SESSION_DATES)}
DATE_ISO = {}
for d in SESSION_DATES:
    mon, rest = d.split(" ", 1)
    day = rest.replace(", 2025", "")
    DATE_ISO[d] = f"2025-{MONTHS[mon]:02d}-{int(day):02d}"


def parse():
    raw = TXT.read_text(encoding="utf-8")
    lines = raw.split("\n")
    cur_date = None
    cur_page = 1
    # stream of (date, page, line) with running heads / page markers / bare page numbers removed
    stream = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        m = PAGE_RE.match(s)
        if m:
            cur_page = int(m.group(1))
            continue
        m = RUNHEAD_RE.match(s)
        if m:
            mday = re.search(r"(\d{1,2}), 2025", s)
            cur_date = f"{m.group(1)} {mday.group(1)}, 2025"
            continue
        if JOURNHEAD_RE.match(s) or PAGENUM_RE.match(s):
            continue
        stream.append((cur_date, cur_page, s))

    # segment into sections on ALL-CAPS headers
    sections = []
    cur = dict(header=None, date=None, page=cur_page, body=[])
    for date, page, s in stream:
        if is_header(s):
            sections.append(cur)
            cur = dict(header=s, date=date, page=page, body=[])
        else:
            if cur["header"] is None:
                cur["date"] = cur["date"] or date
                cur["page"] = page
            cur["body"].append((date, page, s))
    sections.append(cur)
    return sections


def tinio_sections(sections):
    rows = []
    for i, sec in enumerate(sections):
        h = sec["header"] or ""
        if "TINIO" not in h:
            continue
        if not re.match(r"^(INTERPELLATION|MANIFESTATION|PROPOSED AMENDMENT|OBJECTION|TURNO EN CONTRA|"
                        r"VIVA VOCE VOTING|SPONSORSHIP SPEECH|PRIVILEGE SPEECH|EXPLANATION OF VOTE|"
                        r"PARLIAMENTARY INQUIRY|AMENDMENT)", h):
            continue
        # body text + page span
        pages = [p for _, p, _ in sec["body"]] or [sec["page"]]
        text = " ".join(s for _, _, s in sec["body"]).strip()
        text = re.sub(r"\s+", " ", text)
        # context = tail of the preceding section (the recognition sentence)
        ctx = ""
        for j in range(i - 1, -1, -1):
            if sections[j]["header"]:
                ctx = " ".join(s for _, _, s in sections[j]["body"])
                break
        ctx = re.sub(r"\s+", " ", ctx).strip()[-600:]
        label = h
        if "(Continuation)" in label:
            typ = label.split(" OF ")[0].title() + " (continuation)"
        elif label.startswith("INTERPELLATION"):
            typ = "Interpellation"
        elif label.startswith("MANIFESTATION"):
            typ = "Manifestation"
        elif label.startswith("PROPOSED AMENDMENT"):
            typ = "Proposed amendment"
        elif label.startswith("OBJECTION"):
            typ = "Objection"
        elif label.startswith("TURNO EN CONTRA"):
            typ = "Turno en contra speech"
        elif label.startswith("VIVA VOCE"):
            typ = "Viva voce vote"
        else:
            typ = label.title()
        rows.append(dict(
            date_iso=DATE_ISO.get(sec["date"], ""),
            date=sec["date"] or "",
            day_no=DAY_NO.get(sec["date"], 0),
            type=typ,
            label=label,
            text=text,
            context=ctx,
            page_start=min(pages),
            page_end=max(pages),
            citation=f"Journal of the House of Representatives, 20th Congress, 1st Regular Session, "
                     f"Journal No. 15 ({sec['date']}), p. {min(pages)}"
                     + (f"–{max(pages)}" if max(pages) != min(pages) else "") + ".",
        ))
    return rows


def main():
    secs = parse()
    rows = tinio_sections(secs)
    for i, r in enumerate(rows, 1):
        r["n"] = i
    (OUT / "register.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(OUT / "register.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["n", "date_iso", "day_no", "type", "label", "page_start",
                                         "page_end", "text", "citation", "context"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in w.fieldnames})
    # markdown
    md = ["# Rep. Antonio L. Tinio — FY 2026 budget deliberations (Journal No. 15)",
          "",
          f"**{len(rows)} actions across {len({r['day_no'] for r in rows})} session days** — "
          "House of Representatives, 20th Congress, 1st Regular Session, "
          "Journal No. 15 (September 23 – October 10, 2025).", ""]
    for d in sorted({r["day_no"] for r in rows}):
        day_rows = [r for r in rows if r["day_no"] == d]
        md.append(f"## Day {d} — {day_rows[0]['date']} ({len(day_rows)})")
        md.append("")
        for r in day_rows:
            md.append(f"### {r['n']}. {r['type']} — pp. {r['page_start']}"
                      + (f"–{r['page_end']}" if r["page_end"] != r["page_start"] else ""))
            md.append("")
            md.append("> " + r["text"])
            md.append("")
            md.append(f"*{r['citation']}*")
            md.append("")
    (OUT / "register.md").write_text("\n".join(md), encoding="utf-8")
    print(f"{len(rows)} rows, days: {sorted({r['day_no'] for r in rows})}")
    for r in rows:
        print(f"{r['n']:3} day {r['day_no']:2} {r['date_iso']} {r['type']:28} p.{r['page_start']}-{r['page_end']} "
              f"{len(r['text']):5d}ch  {r['label'][:50]}")


if __name__ == "__main__":
    sys.exit(main())
