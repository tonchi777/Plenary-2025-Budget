#!/usr/bin/env python3
"""Print the Journal entries for a day (number, type, page, first 220 chars)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "data" / "register.json").read_text(encoding="utf-8"))
for a in sys.argv[1:]:
    day = int(a)
    for r in REG:
        if r["day_no"] == day:
            print(f"{r['n']:2} [{r['type'][:28]:28}] p.{r['page_start']}-{r['page_end']}: {r['text'][:230]}")
