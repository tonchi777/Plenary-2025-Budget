#!/usr/bin/env python3
"""List 'recognition' moments in a day's YouTube captions.

The floor's formula — "The honorable ... is hereby recognized for his interpellation ... Please
proceed" — survives ASR (as "interpolation"/"interpelation" etc.). Cluster hits into events so
they can be matched against the Journal's per-day entries.

Usage: python3 tools/recognitions.py [day]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))

PAT = re.compile(r"recogni[sz]|interpo|interpel|interpolat|the floor|your time|proceed", re.I)


def load(day):
    parts = {d["day"]: d for d in VID["days"]}[day]["parts"]
    segs = []
    for p in parts:
        f = ROOT / "data" / "captions" / f"{p['id']}.json"
        if not f.exists():
            continue
        for s in json.loads(f.read_text(encoding="utf-8"))["segments"]:
            segs.append(dict(part=p["id"], title=p["title"], t=s["t"], text=s["text"]))
    return segs


def main():
    days = [int(sys.argv[1])] if len(sys.argv) > 1 else [d["day"] for d in VID["days"]]
    for day in days:
        segs = load(day)
        if not segs:
            print(f"day {day}: no captions")
            continue
        hits = []
        for i, s in enumerate(segs):
            if PAT.search(s["text"]) and re.search(r"recogni|interpo|interpel", s["text"], re.I):
                hits.append(i)
        # cluster: hits within 90s of each other
        clusters = []
        for i in hits:
            if clusters and segs[i]["t"] - segs[clusters[-1][-1]]["t"] <= 90:
                clusters[-1].append(i)
            else:
                clusters.append([i])
        print(f"\n=== day {day}: {len(segs)} segs, {len(clusters)} recognition clusters")
        for c in clusters:
            t = segs[c[0]]["t"]
            txt = " ".join(segs[i]["text"] for i in c)[:400]
            print(f"  [{segs[c[0]]['title']:8}] t={t:7.0f} ({t/3600:5.2f}h)  {txt}")


if __name__ == "__main__":
    main()
