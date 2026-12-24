#!/usr/bin/env python3
"""Write data/timecodes.json from the reviewed recognition matches.

Each entry: {"<n>": {"day": D, "part": "a|b|c", "t": seconds}} where t is the moment the Chair
recognises Representative Tinio (or where the Journal action begins). Every value below was
read in the transcript by review_day.py / probe.py; see the notes column in the review log.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REC = json.loads((ROOT / "data" / "recog_dedup.json").read_text(encoding="utf-8"))

# row number -> (day, cluster index) from recog_dedup.json
BY_CLUSTER = {
    1: (1, 0), 3: (1, 1),
    6: (2, 0), 7: (2, 1), 8: (2, 2), 9: (2, 3), 10: (2, 4), 11: (2, 5),
    12: (3, 0), 13: (3, 2), 16: (3, 4), 17: (3, 6), 18: (3, 7), 20: (3, 8), 21: (3, 9), 22: (3, 10),
    23: (4, 0),
    24: (5, 0), 26: (5, 2), 27: (5, 3), 28: (5, 4), 29: (5, 5),
    31: (6, 2), 33: (6, 3), 34: (6, 4), 35: (6, 5),
    36: (7, 0), 39: (7, 1), 40: (7, 2), 41: (7, 4), 42: (7, 5), 44: (7, 6), 45: (7, 7),
    46: (8, 0), 47: (8, 1), 48: (8, 2),
    50: (11, 0),
}
# hand-set: rows whose moment is not a "recognized for his interpellation" cluster
MANUAL = {
    49: dict(day=9, part="a", t=5444),     # "recognize representative Antonio Eltino ... to deliver" the turno en contra
    52: dict(day=12, part="a", t=13327),   # "recognized for his individual amendment" 3:42:07
    53: dict(day=12, part="a", t=13664),   # "which was objected to by the honorable Tino" 3:47:41
    54: dict(day=12, part="a", t=13668),   # viva voce on the motion to reject, 3:47:48
    55: dict(day=12, part="a", t=13711),   # "still have another proposed amendment ... Honorable Baltinho" 3:48:31
    56: dict(day=12, part="a", t=13988),   # second objection, 3:53:13
    57: dict(day=12, part="a", t=13993),   # viva voce on the second discharge, 3:53:13
}

out = {}
for n, (day, ci) in BY_CLUSTER.items():
    c = REC[str(day)][ci]
    out[str(n)] = dict(day=day, part=c["letter"], t=int(c["t"]))
for n, v in MANUAL.items():
    out[str(n)] = v

p = ROOT / "data" / "timecodes.json"
p.write_text(json.dumps(dict(sorted(out.items(), key=lambda kv: int(kv[0]))), indent=1), encoding="utf-8")
print(len(out), "timecodes written")
print(sorted(int(k) for k in out))
