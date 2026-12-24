#!/usr/bin/env python3
"""Score Journal entries against recognition moments in the day's transcript.

Candidate points = moments the Chair recognises an interpellator ("... is recognized ...
proceed" / "I move that we recognize ... to interpellate ..."), in any language variant.
Each entry is scored by how many of its rare Journal terms appear in the 25 minutes after
each candidate; the assignment is then forced to be monotonic within a day.

    python3 tools/locate2.py [day ...]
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

STOP = set("""the of and to in a is that for it as was with be by on not he she they this are from at
or have has had but which their his her an will would there can one all were we you your its so
if when what who whom how why than then them these those been being also such into upon said
stated noted explained replied asked inquired further moreover however therefore regarding
concerning whether wherein whereby thereof hereby member members representative representatives
house bill no section proposed budget department secretary chair speaker madam mr hon honorable
congress congressman plenary interpellation question query inquiry answer response year years
2023 2024 2025 2026 one two three first second third ang ng sa at na ay mga po opo yung yun ito
iyon ano sino paano bakit kung para hindi oo siya nila kanilang kanyang dapat lamang din rin
verbatim journal said that same which their""".split())

WORD = re.compile(r"[a-z0-9]+")
RECOG = re.compile(r"recogni|kilala|kinikilala|kinilala|interpel|interpolat|interpolate|interpellation", re.I)
NAME = re.compile(r"\b(?:tinio|tino|tineo|tenyo)\b", re.I)


def wtok(s):
    return WORD.findall(s.lower())


def load_day(day):
    segs = []
    for i, p in enumerate(BY_DAY[day]["parts"]):
        f = ROOT / "data" / "captions" / f"{p['id']}.json"
        if not f.exists():
            continue
        for s in json.loads(f.read_text(encoding="utf-8"))["segments"]:
            segs.append(dict(letter="abc"[i], title=p["title"], t=s["t"], text=s["text"]))
    return segs


def events(segs):
    """Recognition events: clusters of RECOG segments (and name mentions)."""
    idx = [i for i, s in enumerate(segs) if RECOG.search(s["text"]) or NAME.search(s["text"])]
    clusters = []
    for i in idx:
        if clusters and i - clusters[-1][-1] <= 6:
            clusters[-1].append(i)
        else:
            clusters.append([i])
    out = []
    for c in clusters:
        txt = " ".join(segs[i]["text"] for i in c)
        if not re.search(r"recogni|kilala|interpel|interpo|interpol", txt, re.I):
            continue
        out.append(dict(seg=c[0], t=segs[c[0]]["t"], title=segs[c[0]]["title"],
                        text=txt[:240], name=bool(NAME.search(txt))))
    return out


def main():
    days = [int(x) for x in sys.argv[1:]] or [d["day"] for d in VID["days"]]
    for day in days:
        segs = load_day(day)
        if not segs:
            continue
        df = Counter()
        for s in segs:
            for w in set(wtok(s["text"])):
                df[w] += 1
        ev = events(segs)
        # per-event word set over [t, t+1500s] same part
        evsets = [set() for _ in ev]
        # build per-event window tokens properly
        byletter = {}
        for i, s in enumerate(segs):
            byletter.setdefault(s["letter"], []).append((i, s))
        for k, e in enumerate(ev):
            letter = segs[e["seg"]]["letter"]
            ws = set()
            for i, s in byletter[letter]:
                if e["t"] <= s["t"] <= e["t"] + 1500:
                    ws.update(wtok(s["text"]))
            evsets[k] = ws
        rows = [r for r in REG if r["day_no"] == day]
        print(f"\n==== day {day}: {len(segs)} segs, {len(ev)} events, {len(rows)} rows")
        for k, e in enumerate(ev):
            print(f"  ev{k:<2} {e['title']:9} {e['t']/3600:5.2f}h name={int(e['name'])} {e['text'][:110]}")
        for r in rows:
            toks = [w for w in wtok(r["text"]) if len(w) > 3 and w not in STOP]
            rare = [w for w in dict.fromkeys(toks) if df.get(w, 0) <= 5][:20]
            scores = []
            for k, e in enumerate(ev):
                sc = sum(1.0 / (1 + math.log1p(df.get(w, 1))) for w in rare if w in evsets[k])
                scores.append((round(sc, 2), k))
            scores.sort(reverse=True)
            print(f"\n #{r['n']} [{r['type'][:24]:24}] p.{r['page_start']} {r['text'][:100]}")
            print(f"     rare: {rare[:12]}")
            for sc, k in scores[:4]:
                print(f"     {sc:5} ev{k:<2} {ev[k]['title']:9} {ev[k]['t']/3600:5.2f}h  {ev[k]['text'][:100]}")


if __name__ == "__main__":
    main()
