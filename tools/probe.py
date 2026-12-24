#!/usr/bin/env python3
"""Show where phrases occur in a day's caption transcript.

    python3 tools/probe.py <day> "phrase one" "phrase two" [--win N]

Prints each occurrence as: part title, HH:MM:SS, ±N caption lines before/after.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
BY_DAY = {d["day"]: d for d in VID["days"]}


def hms(t):
    t = int(t)
    return f"{t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}"


def load(day):
    out = []
    for i, p in enumerate(BY_DAY[day]["parts"]):
        f = ROOT / "data" / "captions" / f"{p['id']}.json"
        if not f.exists():
            continue
        for s in json.loads(f.read_text(encoding="utf-8"))["segments"]:
            out.append(dict(letter="abc"[i], title=p["title"], t=s["t"], text=s["text"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day", type=int)
    ap.add_argument("phrases", nargs="+")
    ap.add_argument("--win", type=int, default=2)
    ap.add_argument("--max", type=int, default=25)
    a = ap.parse_args()
    segs = load(a.day)
    if not segs:
        sys.exit("no captions")
    for ph in a.phrases:
        rx = re.compile(ph, re.I)
        print(f"\n########## /{ph}/")
        n = 0
        for i, s in enumerate(segs):
            if rx.search(s["text"]):
                n += 1
                if n > a.max:
                    print("   ... more")
                    break
                lo = max(0, i - a.win)
                hi = min(len(segs), i + a.win + 1)
                print(f"\n  [{s['title']}] {hms(s['t'])} (seg {i})")
                for j in range(lo, hi):
                    mark = ">>" if j == i else "  "
                    print(f"   {mark} {hms(segs[j]['t'])} {segs[j]['text'][:160]}")


if __name__ == "__main__":
    main()
