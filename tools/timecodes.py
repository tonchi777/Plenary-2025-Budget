#!/usr/bin/env python3
"""Propose timecodes for the Journal entries from the day's YouTube captions.

Method: the House's recognition formula ("the honorable ... is hereby recognized for his
interpellation ... please proceed") mostly survives ASR. Find those moments, then score each
against the Journal entry's rare keywords in the 25 minutes that follow. Print the candidates
for review; nothing here writes a final timecode.

    python3 tools/timecodes.py [day ...]
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "data" / "register.json").read_text(encoding="utf-8"))
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
BY_DAY = {d["day"]: d for d in VID["days"]}
CAPD = ROOT / "data" / "captions"

STOP = set("""the of and to in a is that for it as was with be by on not he she they this are from at or
have has had but which their his her an will would there can one all were we you your i've i'm
its so if when what who whom how why than then them these those been being also such into upon
said stated noted explained replied asked inquired further moreover however therefore regarding
concerning whether wherein whereby thereof hereby said member members representative
representatives house bill no section proposed budget department secretary chair speaker madam mr
hon honorable congress congressman plenary interpellation question query inquiry answer response
year years 2023 2024 2025 2026 one two three first second third ang ng sa at na ay mga po opo
yung yun ito iyon ano sino paano bakit kung para hindi oo""".split())

WORD = re.compile(r"[a-z0-9]+")
REC = re.compile(r"recogni[sz]|interpel|interpo|interpolat", re.I)


def wlist(s):
    return WORD.findall(s.lower())


def load_day_caps(day):
    """All segments of the day in play order: dict(letter, part, idx, t, text)."""
    out = []
    for i, p in enumerate(BY_DAY[day]["parts"]):
        f = CAPD / f"{p['id']}.json"
        if not f.exists():
            continue
        segs = json.loads(f.read_text(encoding="utf-8"))["segments"]
        for k, s in enumerate(segs):
            out.append(dict(letter="abc"[i], part=p, idx=k, t=s["t"], text=s["text"]))
    return out


def rec_events(segs):
    """Cluster recognition-language hits into events (first seg index)."""
    hits = [i for i, s in enumerate(segs) if REC.search(s["text"])]
    clusters = []
    for i in hits:
        if clusters and segs[i]["t"] - segs[clusters[-1][-1]]["t"] <= 45 and \
           segs[i]["letter"] == segs[clusters[-1][-1]]["letter"]:
            clusters[-1].append(i)
        else:
            clusters.append([i])
    return clusters


def key_terms(text, df):
    """Distinctive terms from the Journal narrative: numbers, capitalised phrases, rare words."""
    out = []
    for m in re.finditer(r"(?:₱|P)?\s?([0-9][0-9,.]*)\s+(billion|million|trillion)", text):
        out.append(f"{m.group(1)} {m.group(2)}")
    for m in re.finditer(r"(?:[A-Z][A-Za-z'’.-]+(?:\s+(?:of|and|the|for|on|to|in))?\s+){1,3}[A-Z][A-Za-z'’.-]+", text):
        p = m.group(0).strip()
        if 8 < len(p) < 60:
            out.append(p)
    ws = [w for w in wlist(text) if len(w) > 4 and w not in STOP]
    seen = []
    for w in ws:
        if w not in seen:
            seen.append(w)
    return out, seen


def hit_times(term_words, segs):
    """Segment indices where the term (list of words) occurs contiguously."""
    terms = term_words
    if not terms:
        return []
    res = []
    n = len(terms)
    for i in range(len(segs)):
        pass
    # use the flattened word stream per part for simplicity
    stream = []
    for i, s in enumerate(segs):
        for w in wlist(s["text"]):
            stream.append((i, w))
    for k in range(len(stream) - n + 1):
        if all(stream[k + j][1] == terms[j] for j in range(n)):
            res.append(stream[k][0])
    return res


def main():
    days = [int(x) for x in sys.argv[1:]] or [d["day"] for d in VID["days"]]
    out = {}
    for day in days:
        segs = load_day_caps(day)
        if not segs:
            print(f"== day {day}: no captions")
            continue
        # document frequency of words across the whole day (lower = rarer)
        df = Counter()
        for s in segs:
            for w in set(wlist(s["text"])):
                df[w] += 1
        events = rec_events(segs)
        ev_info = []
        for c in events:
            txt = " ".join(segs[i]["text"] for i in c)[:300]
            ev_info.append(dict(letter=segs[c[0]]["letter"], t=segs[c[0]]["t"],
                                part_title=segs[c[0]]["part"]["title"], text=txt))
        rows = [r for r in REG if r["day_no"] == day]
        print(f"\n==== day {day}: {len(segs)} segs, {len(events)} recognition events, {len(rows)} rows")
        for k, e in enumerate(ev_info):
            print(f"   ev{k:<2} {e['part_title']:9} {e['t']/3600:5.2f}h  {e['text'][:150]}")
        for r in rows:
            phrases, words = key_terms(r["text"], df)
            # IDF-weighted keyword set: rare words (df<=4) and phrases
            rare = [w for w in words if df.get(w, 0) <= 4][:25]
            scores = []
            for k, ev in enumerate(ev_info):
                # time window: event t .. +25 min in same part (and next part start)
                win_txt = []
                for s in segs:
                    if s["letter"] == ev["letter"] and ev["t"] <= s["t"] <= ev["t"] + 1500:
                        win_txt.append(s["text"])
                wt = " ".join(win_txt).lower()
                ww = set(wlist(wt))
                sc = sum(1.0 / (1 + math.log1p(df.get(w, 1))) for w in rare if w in ww)
                # phrase bonus
                for p in phrases:
                    if p.lower() in wt:
                        sc += 2.0
                scores.append((sc, k))
            scores.sort(reverse=True)
            print(f"\n  #{r['n']} [{r['type']}] p.{r['page_start']} :: {r['text'][:120]}")
            print(f"      rare: {rare[:10]}")
            for sc, k in scores[:3]:
                ev = ev_info[k]
                print(f"      -> ev{k} {ev['part_title']} {ev['t']/3600:5.2f}h score {sc:5.2f}  "
                      f"{ev['text'][:120]}")
            out.setdefault(str(day), []).append(dict(
                n=r["n"], top=[dict(event=k, letter=ev_info[k]["letter"], t=ev_info[k]["t"],
                                    part=ev_info[k]["part_title"], score=round(sc, 2),
                                    text=ev_info[k]["text"]) for sc, k in scores[:3]]))
    (ROOT / "data" / "candidates2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
