#!/usr/bin/env python3
"""Find 'recognized ... for his/her interpellation' moments naming Tinio / ACT Teachers.

Lists candidate recognition moments per day with the passage that follows, so each can be
matched by hand to a Journal entry. Also tries a first automatic pairing with the day's plain
'Interpellation' rows in order.

    python3 tools/recognize_tinio.py [day ...]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "data" / "register.json").read_text(encoding="utf-8"))
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
BY_DAY = {d["day"]: d for d in VID["days"]}

NAME = re.compile(r"teachers|tin(i|h|e)o|\btino\b|eltin|\bact\b|acters|actachers|actist|party list act", re.I)
REC = re.compile(r"recogni|kilala|interpel|interpo|interpolat", re.I)


def hms(t):
    t = int(t)
    return f"{t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}"


def clusters_for(day):
    out = []
    for i, p in enumerate(BY_DAY[day]["parts"]):
        f = ROOT / "data" / "captions" / f"{p['id']}.json"
        segs = json.loads(f.read_text(encoding="utf-8"))["segments"]
        k = 0
        while k < len(segs):
            ctx = " ".join(x["text"] for x in segs[max(0, k - 2):k + 3])
            if NAME.search(ctx) and REC.search(ctx):
                # extend cluster
                j = k
                while j + 1 < len(segs) and j + 1 < k + 8 and \
                        segs[j + 1]["t"] - segs[j]["t"] < 25 and \
                        (NAME.search(segs[j + 1]["text"]) or REC.search(segs[j + 1]["text"])):
                    j += 1
                txt = " ".join(x["text"] for x in segs[max(0, k - 2):min(len(segs), j + 4)])
                # must look like a recognition of an interpellator, not a passing mention
                if re.search(r"recogni|kilala", txt, re.I) and re.search(r"interpel|interpo|interpolat", txt, re.I):
                    out.append(dict(letter="abc"[i], title=p["title"], t=round(segs[k]["t"]),
                                    text=txt[:400],
                                    after=" ".join(x["text"] for x in segs[j + 1:j + 12])[:300]))
                k = j + 1
            else:
                k += 1
    return out


def main():
    days = [int(x) for x in sys.argv[1:]] or [d["day"] for d in VID["days"]]
    for day in days:
        cl = clusters_for(day)
        rows = [r for r in REG if r["day_no"] == day and r["type"] == "Interpellation"]
        print(f"\n########## day {day}: {len(cl)} recognition clusters, {len(rows)} plain-interpellation rows")
        for i, c in enumerate(cl):
            print(f"  c{i:<2} {c['title']:9} {hms(c['t'])}  {c['text'][:210]}")
            print(f"        after: {c['after'][:200]}")
        for r in rows:
            print(f"  ROW {r['n']} p.{r['page_start']}: {r['text'][:150]}")


if __name__ == "__main__":
    main()
