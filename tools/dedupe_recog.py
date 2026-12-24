#!/usr/bin/env python3
"""Dedupe recognition clusters per day and pair them with the plain 'Interpellation' rows."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recognize_tinio as rt

REG = rt.REG
out = {}
for d in rt.VID["days"]:
    day = d["day"]
    cl = rt.clusters_for(day)
    ded = []
    for c in cl:
        if ded and c["letter"] == ded[-1]["letter"] and abs(c["t"] - ded[-1]["t"]) <= 90:
            continue
        ded.append(c)
    rows = [r for r in REG if r["day_no"] == day and r["type"] == "Interpellation"]
    print(f"day {day:2}: clusters={len(cl)} dedup={len(ded)} plain_rows={len(rows)}")
    for i, c in enumerate(ded):
        print(f"   {i:2} {c['title']:9} {rt.hms(c['t'])} {c['text'][:100]}")
    out[day] = ded
Path("/home/tonchi/Github/Plenary-2025-Budget/data/recog_dedup.json").write_text(
    json.dumps({str(k): v for k, v in out.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
