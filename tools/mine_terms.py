#!/usr/bin/env python3
"""Mine candidate proper nouns from the Journal + captions for the glossary build."""
import json, re, glob, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
J = (ROOT / "source" / "Journal-01611-20250923.txt").read_text(encoding="utf-8", errors="ignore")
REG = json.loads((ROOT / "data" / "register.json").read_text(encoding="utf-8"))

# --- Journal: names after titles
name_pat = re.compile(r"\b(?:Representative|Rep\.|Speaker|Chairman|Chairperson|Secretary|Undersecretary|"
                      r"Director|Commissioner|Judge|Justice|Mayor|Governor|Atty\.|Mr\.|Ms\.|Honorable)\s+"
                      r"([A-Z][A-Za-zñÑ'\-]+(?:\s+[A-Z][A-Za-zñÑ'\-]+){0,3})")
c = collections.Counter()
for m in name_pat.finditer(J):
    c[m.group(1)] += 1
print("== names after titles, journal, top 80")
for k, v in c.most_common(80):
    print(f"{v:5d}  {k}")

# --- capitals phrases in journal
cap = re.compile(r"\b(?:[A-Z]{2,}(?:\s+[A-Z]{2,}){0,4}|[A-Z][a-z]+(?:\s+(?:of|for|and|the)\s+)?(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}))")
c2 = collections.Counter(m.group(0) for m in cap.finditer(J))
print("\n== journal capitalised phrases, top 100")
for k, v in c2.most_common(100):
    print(f"{v:5d}  {k}")

# --- register text: capitalized phrases
J2 = "\n".join(r["text"] for r in REG)
c3 = collections.Counter(m.group(0) for m in cap.finditer(J2))
print("\n== register phrases, top 120")
for k, v in c3.most_common(120):
    print(f"{v:5d}  {k}")

# --- captions: honorific + words
hon = re.compile(r"\b(?:honorable|hon\.?|representative|rep\.?|speaker|secretary|director|undersecretary|"
                 r"chairman|chairperson|commissioner|governor|mayor)\s+([a-z][a-z'\-]+(?:\s+[a-z][a-z'\-]+){0,2})", re.I)
c4 = collections.Counter()
for f in glob.glob(str(ROOT / "data" / "captions" / "*.json")):
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    txt = " ".join(s["text"] for s in d["segments"])
    for m in hon.finditer(txt):
        c4[m.group(1).lower()] += 1
print("\n== captions: after honorific, top 120")
for k, v in c4.most_common(120):
    print(f"{v:5d}  {k}")
