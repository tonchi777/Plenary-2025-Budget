#!/usr/bin/env python3
"""Print each deduped recognition cluster of a day with a longer 'after' passage."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
BY_DAY = {d["day"]: d for d in VID["days"]}
REC = json.loads((ROOT / "data" / "recog_dedup.json").read_text(encoding="utf-8"))


def hms(t):
    t = int(t)
    return f"{t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}"


def main():
    day = int(sys.argv[1])
    win = int(sys.argv[2]) if len(sys.argv) > 2 else 14
    parts = {p["id"]: p for p in BY_DAY[day]["parts"]}
    # map letter to part
    lmap = {"abc"[i]: p for i, p in enumerate(BY_DAY[day]["parts"])}
    for i, c in enumerate(REC[str(day)]):
        p = lmap[c["letter"]]
        segs = json.loads((ROOT / "data" / "captions" / f"{p['id']}.json").read_text(encoding="utf-8"))["segments"]
        k = next(k for k, s in enumerate(segs) if s["t"] >= c["t"])
        print(f"\n=== c{i} {c['title']} {hms(c['t'])} (seg {k})")
        print("   " + " ".join(s["text"] for s in segs[max(0, k - 1):k + win])[:900])


if __name__ == "__main__":
    main()
