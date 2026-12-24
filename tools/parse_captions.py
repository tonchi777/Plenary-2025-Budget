#!/usr/bin/env python3
"""Parse YouTube auto-caption VTT (rolling 2-line format) into timed segments.

Emits data/captions/<video_id>.json = {"id":..., "segments":[{"t": float, "text": str}, ...]}

The auto caption format repeats the previous line: each cue carries 1-2 lines where the last
line is the new text. We keep the last non-empty line per cue, dropping immediate repeats,
and strip inline <timestamps> and <c> tags.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CAP = ROOT / "captions"
OUT = ROOT / "data" / "captions"
OUT.mkdir(parents=True, exist_ok=True)

CUE_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3}) --> ")
TAG_RE = re.compile(r"<[^>]+>")


def parse(path):
    segs = []
    last = ""
    lines = path.read_text(encoding="utf-8").split("\n")
    i = 0
    while i < len(lines):
        m = CUE_RE.match(lines[i])
        if not m:
            i += 1
            continue
        t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000
        texts = []
        i += 1
        while i < len(lines) and lines[i].strip():
            if CUE_RE.match(lines[i]):
                break
            texts.append(lines[i])
            i += 1
        # keep the last non-empty line: that is the freshly spoken text
        clean = [TAG_RE.sub("", ln).strip() for ln in texts]
        clean = [c for c in clean if c and c != "[Music]" and c != " "]
        if not clean:
            continue
        txt = clean[-1]
        if txt == last:
            continue
        last = txt
        if segs and t - segs[-1]["t"] < 0.05 and abs(len(txt) - len(segs[-1]["text"])) < 200:
            # same moment, skip near-duplicate
            pass
        segs.append({"t": round(t, 2), "text": txt})
    return segs


def main():
    files = sorted(CAP.glob("*.en.vtt"))
    if not files:
        sys.exit("no captions yet")
    for f in files:
        vid = f.name[:-len(".en.vtt")]
        segs = parse(f)
        out = OUT / f"{vid}.json"
        out.write_text(json.dumps({"id": vid, "segments": segs}, ensure_ascii=False), encoding="utf-8")
        print(f"{vid}: {len(segs)} segments, last t={segs[-1]['t']/3600:.2f}h")


if __name__ == "__main__":
    main()
