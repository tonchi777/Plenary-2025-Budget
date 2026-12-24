#!/usr/bin/env python3
"""Check how the captions render a list of target terms (exact + fuzzy variants)."""
import json, re, glob, collections, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
tok = collections.Counter()
big = collections.Counter()
for f in glob.glob(str(ROOT / "data" / "captions" / "*.json")):
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    for s in d["segments"]:
        ws = re.findall(r"[A-Za-z0-9'\-]+", s["text"])
        for w in ws:
            tok[w.lower()] += 1
        for a, b in zip(ws, ws[1:]):
            big[(a.lower(), b.lower())] += 1

targets = ["philhealth", "deped", "ched", "tesda", "dbm", "dpwh", "gaa", "nep", "gab", "elcac",
           "ntf", "akap", "pantawid", "4ps", "unprogrammed", "appropriations", "interpellation",
           "quorum", "viva", "voce", "turno", "contra", "saro", "lgu", "lgsf", "pamana", "ncip",
           "doh", "dswd", "dpwh", "mmda", "pnp", "dnd", "afp", "coa", "dilg", "doj", "doe", "dof",
           "dar", "da", "dot", "dfa", "dict", "dmw", "dole", "dti", "denr", "nia", "nea", "erc",
           "barangay", "barrm", "barsc", "bicam", "house", "congress", "senate", "speaker", "suansing",
           "romualdez", "romalde", "lagdameo", "elago", "co", "cua", "poe", "tan", "garin", "salceda"]
for t in targets:
    exact = tok[t]
    var = [(c, w) for w, c in tok.items()
           if w != t and len(w) >= 3 and difflib.SequenceMatcher(None, w, t).ratio() >= 0.78 and c >= 5]
    var.sort(reverse=True)
    print(f"{t:18s} exact={exact:6d}  variants={var[:8]}")
