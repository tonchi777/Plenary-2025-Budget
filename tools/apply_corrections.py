#!/usr/bin/env python3
"""Apply data/corrections.json to the YouTube captions and the Wizper transcripts.

    python3 tools/apply_corrections.py            # write corrected copies + report
    python3 tools/apply_corrections.py --audit    # print rule counts + example contexts (no writes)

Outputs
  data/captions_corrected/<video>.json   same shape as data/captions, text carries markers:
                                          \x01<original>\x02<corrected>\x03  (changed spans only)
  data/wizper_corrected/<clip>.json      same shape as data/wizper, chunks marked the same way
  data/corrections_report.json           totals per rule, per file
"""
import argparse
import difflib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = json.loads((ROOT / "data" / "corrections.json").read_text(encoding="utf-8"))["rules"]
COMPILED = []
for r in RULES:
    flags = re.IGNORECASE
    f = r.get("flags", "i")
    if "c" in f and "i" not in f:
        flags = 0
    COMPILED.append((r, re.compile(r["pattern"], flags)))

M1, M2, M3 = "\x01", "\x02", "\x03"


def clean(text):
    """Apply every rule in order; return (corrected_text, {rule_id: count})."""
    counts = {}
    for r, pat in COMPILED:
        text, n = pat.subn(r["replace"], text)
        if n:
            counts[r["id"]] = n
    return text, counts


def mark(raw, corrected):
    """Wrap the spans where corrected differs from raw, word by word:
    \\x01raw phrase\\x02corrected phrase\\x03."""
    if raw == corrected:
        return corrected
    a, b = raw.split(" "), corrected.split(" ")
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            out.append(" ".join(b[j1:j2]))
        else:
            new = " ".join(b[j1:j2])
            old = " ".join(a[i1:i2])
            out.append(M1 + old + M2 + new + M3 if new else "")
    return " ".join(x for x in out if x != "")



def fix_text(raw):
    corrected, counts = clean(raw)
    return mark(raw, corrected), counts


def process_captions(write=True):
    src_dir = ROOT / "data" / "captions"
    dst_dir = ROOT / "data" / "captions_corrected"
    if write:
        dst_dir.mkdir(parents=True, exist_ok=True)
    totals = {}
    files = {}
    for f in sorted(src_dir.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        fcounts = {}
        segs = []
        for s in d["segments"]:
            marked, c = fix_text(s["text"])
            for k, v in c.items():
                fcounts[k] = fcounts.get(k, 0) + v
                totals[k] = totals.get(k, 0) + v
            segs.append({"t": s["t"], "text": marked})
        files[f.name] = fcounts
        if write:
            out = {"id": d.get("id"), "language": d.get("language"),
                   "generated": d.get("generated"), "segments": segs}
            (dst_dir / f.name).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return totals, files


def process_wizper(write=True):
    src_dir = ROOT / "data" / "wizper"
    dst_dir = ROOT / "data" / "wizper_corrected"
    if write:
        dst_dir.mkdir(parents=True, exist_ok=True)
    totals, files = {}, {}
    for f in sorted(src_dir.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("chunks"):
            continue
        fcounts = {}
        chunks = []
        for c in d["chunks"]:
            marked, cnt = fix_text(c["text"])
            for k, v in cnt.items():
                fcounts[k] = fcounts.get(k, 0) + v
                totals[k] = totals.get(k, 0) + v
            chunks.append({"t": c["t"], "t_end": c["t_end"], "text": marked})
        files[f.name] = fcounts
        if write:
            out = dict(d)
            out["text"] = clean(d["text"])[0]
            out["chunks"] = chunks
            (dst_dir / f.name).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return totals, files


def audit():
    """Print per-rule counts and up to 2 example contexts from the raw captions."""
    hits = {r["id"]: [] for r in RULES}
    texts = []
    for f in sorted((ROOT / "data" / "captions").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        texts.append(" ".join(s["text"] for s in d["segments"]))
    corpus = "\n".join(texts)
    for r, pat in COMPILED:
        for m in pat.finditer(corpus):
            if len(hits[r["id"]]) < 3:
                hits[r["id"]].append(corpus[max(0, m.start() - 45):m.end() + 45].replace("\n", " "))
    for r in RULES:
        n = len(re.findall(COMPILED[[x[0]["id"] for x in COMPILED].index(r["id"])][1], corpus))
        print(f"{r['id']:24s} {n:5d}  -> {r['replace']}")
        for h in hits[r["id"]][:2]:
            print(f"      ...{h}...")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    if a.audit:
        audit()
        return
    write = not a.no_write
    ct, cf = process_captions(write)
    wt, wf = process_wizper(write)
    report = {
        "generated": "run of tools/apply_corrections.py",
        "captions": {"totals": ct, "total_substitutions": sum(ct.values()), "files": cf},
        "wizper": {"totals": wt, "total_substitutions": sum(wt.values()), "files": wf},
    }
    if write:
        (ROOT / "data" / "corrections_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("captions:", sum(ct.values()), "substitutions over", len(cf), "files")
    print("wizper  :", sum(wt.values()), "substitutions over", len(wf), "clips")
    allt = {}
    for k, v in list(ct.items()) + list(wt.items()):
        allt[k] = allt.get(k, 0) + v
    for k, v in sorted(allt.items(), key=lambda x: -x[1])[:25]:
        print(f"  {k:24s} {v}")


if __name__ == "__main__":
    main()
