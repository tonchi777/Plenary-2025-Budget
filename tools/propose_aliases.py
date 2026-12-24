#!/usr/bin/env python3
"""Propose alias->canonical name corrections from the Journal roster vs caption tokens."""
import json, re, glob, collections, difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
J = (ROOT / "source" / "Journal-01611-20250923.txt").read_text(encoding="utf-8", errors="ignore")

# names after titles
name_pat = re.compile(r"\b(?:Representative|Rep\.|Speaker|Chairman|Chairperson|Secretary|"
                      r"Undersecretary|Director|Commissioner|Mayor|Governor|Honorable|Hon\.)\s+"
                      r"([A-Z][A-Za-zñÑ'\-]+)")
surn = collections.Counter(m.group(1) for m in name_pat.finditer(J))
roster = [n for n, c in surn.items() if c >= 5]
print("roster", len(roster), roster)

# caption token freq
tok = collections.Counter()
CAPS = {}
for f in glob.glob(str(ROOT / "data" / "captions" / "*.json")):
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    for s in d["segments"]:
        for w in re.findall(r"[A-Za-zñÑ'\-]+", s["text"]):
            tok[w.lower()] += 1

skip = {"general", "majority", "minority", "speaker", "sponsor", "colleague", "committee", "house",
        "motion", "session", "chair", "order", "members", "member", "gentleman", "lady", "point"}
proposals = []
for w, c in tok.items():
    if c < 12 or len(w) < 4 or w in skip:
        continue
    best = difflib.get_close_matches(w, [r.lower() for r in roster], n=1, cutoff=0.8)
    if best:
        canon = roster[[r.lower() for r in roster].index(best[0])]
        if w != canon.lower():
            proposals.append((c, w, canon))
proposals.sort(reverse=True)
print(f"\n{len(proposals)} candidate surname variants (cutoff 0.8):")
for c, w, canon in proposals[:80]:
    print(f"{c:5d}  {w} -> {canon}")
