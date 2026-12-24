#!/usr/bin/env python3
"""Candidate timecodes: locate each Journal entry in that day's YouTube captions.

For each register row, pick rare content words/phrases from the Journal narrative and find
where they occur in the day's caption stream. Prints the top candidates with a snippet so a
human (or the agent) can confirm. Writes data/candidates.json.
"""
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REG = json.loads((ROOT / "data" / "register.json").read_text(encoding="utf-8"))
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))

STOP = set("""the of and to in a is that for it as was with be by on not he she they this are from at or
have has had but which their his her an will would there can one all were we you your i've i'm it's
its so if when what who whom how why than then them these those were been being also such been into
upon said stated noted explained replied asked inquired further moreover however therefore regarding
regarding concerning whether wherein whereby thereof hereby thereof said that the said member members
representative representatives house bill no section proposed budget department secretary chair
speaker madam mr hon honorable congress congressman plenary interpellation question query
inquiry answer response year years 2025 2026 2024 2023""".split())

WRE = re.compile(r"[a-z0-9]+")


def words(s):
    return WRE.findall(s.lower())


def load_day(day):
    """Return (segs, word_times) across parts, with per-part offsets in seconds."""
    segs = []
    parts = {d["day"]: d for d in VID["days"]}[day]["parts"]
    for part in parts:
        f = ROOT / "data" / "captions" / f"{part['id']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        for s in d["segments"]:
            segs.append(dict(part=part["id"], title=part["title"], t=s["t"], text=s["text"]))
    return segs


def key_phrases(text, day_ctr, day_words):
    """Rare keywords: numbers-with-units, quoted phrases, and rare words."""
    cands = []
    # money / quantities: "P142 billion" / "142 billion" / "P22.5 billion"
    for m in re.finditer(r"(?:₱|P)?\s?([0-9][0-9,.]*)\s+(billion|million|trillion)", text):
        num = m.group(1).replace(",", "")
        unit = m.group(2)
        cands.append(f"{num} {unit}")
        if "." not in num and len(num) > 2:
            cands.append(num)
    # capitalised runs: "Performance-Based Bonus", "Department of Budget and Management"
    for m in re.finditer(r"(?:[A-Z][A-Za-z'’.-]+(?:\s+(?:of|and|the|for|on|to|in))*\s+){1,4}[A-Z][A-Za-z'’.-]+", text):
        p = m.group(0).strip()
        if len(p) > 8:
            cands.append(p)
    # rare words
    ws = [w for w in words(text) if len(w) > 4 and w not in STOP]
    freq = Counter(ws)
    ranked = sorted(freq, key=lambda w: (day_ctr.get(w, 0) + 1) * 1.0 / freq[w])
    cands += ranked[:14]
    out, seen = [], set()
    for c in cands:
        k = c.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(c)
    return out[:22]


def score(name, segs, day_words, day_ctr):
    """Return list of (score, seg_index) candidate starts."""
    q = words(name)
    if not q:
        return []
    hits = []
    n = len(q)
    if n == 1:
        w = q[0]
        hits = [i for i, (_, wt) in enumerate(day_words) if wt == w]
    else:
        # contiguous sequence match
        for i in range(len(day_words) - n + 1):
            if all(day_words[i + k][1] == q[k] for k in range(n)):
                hits.append(i)
    return hits


def main():
    out = {}
    for d in VID["days"]:
        day = d["day"]
        segs = load_day(day)
        if not segs:
            continue
        # build word stream with (seg_index, word)
        day_words = []
        for si, s in enumerate(segs):
            for w in words(s["text"]):
                day_words.append((si, w))
        day_ctr = Counter(w for _, w in day_words)
        rows = [r for r in REG if r["day_no"] == day]
        res = []
        for r in rows:
            kp = key_phrases(r["text"], day_ctr, day_words)
            cand_times = defaultdict(float)
            detail = {}
            for p in kp:
                idxs = score(p, segs, day_words, day_ctr)
                if not idxs:
                    continue
                # rare term weight
                wgt = 1.0 / (1 + math.log1p(len(idxs)))
                for k in idxs[:40]:
                    si = day_words[k][0]
                    t = segs[si]["t"]
                    # bucket by 5-minute window
                    b = int(t // 300)
                    cand_times[b] += wgt
                    detail.setdefault(b, set()).add(p)
            best = sorted(cand_times.items(), key=lambda x: -x[1])[:4]
            cands = []
            for b, sc in best:
                # the first matching segment inside that bucket
                t0 = b * 300
                si = next((i for i, s in enumerate(segs) if s["t"] >= t0 and
                           (i == 0 or segs[i - 1]["t"] < t0) or s["t"] >= t0), 0)
                snippet = " ".join(s["text"] for s in segs[si:si + 4])[:260]
                cands.append(dict(bucket_min=b * 5, t=segs[si]["t"], part=segs[si]["part"],
                                  title=segs[si]["title"], score=round(sc, 2),
                                  terms=sorted(detail[b])[:6], snippet=snippet))
            res.append(dict(n=r["n"], type=r["type"], page=r["page_start"], keys=kp[:10],
                            cands=cands))
        out[day] = res
        print(f"== day {day} ({len(rows)} rows, {len(segs)} caption segs)")
        for r in res:
            print(f"  #{r['n']} [{r['type']}] keys={r['keys'][:5]}")
            for c in r["cands"][:3]:
                print(f"      {c['title']:10} {c['t']/3600:6.2f}h (bucket {c['bucket_min']:>4}m) "
                      f"score {c['score']:4} terms={c['terms'][:4]}")
                print(f"         {c['snippet'][:150]}")
    (ROOT / "data" / "candidates.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
