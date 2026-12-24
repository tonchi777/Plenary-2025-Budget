#!/usr/bin/env python3
"""Fetch YouTube auto-caption transcripts for the 20 HB 4058 session videos.

Uses youtube-transcript-api (its listing/transcript endpoint is not the timedtext URL that
was answering 429). Prefers English, falls back to Filipino (some sessions are auto-captioned
in Filipino only). Writes data/captions/<id>.json = {"id","language","generated","segments":[{t,text}]}

    python3 tools/fetch_captions_api.py [video_id ...]
"""
import json
import sys
from pathlib import Path

from youtube_transcript_api import YouTubeTranscriptApi

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "captions"
OUT.mkdir(parents=True, exist_ok=True)
VID = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))

PREF = ["en", "en-US", "en-GB", "fil", "fil-PH"]


def main():
    ids = sys.argv[1:] or [p["id"] for d in VID["days"] for p in d["parts"]]
    api = YouTubeTranscriptApi()
    for vid in ids:
        out = OUT / f"{vid}.json"
        if out.exists() and len(sys.argv) == 1:
            print("skip", vid)
            continue
        try:
            lst = list(api.list(vid))
        except Exception as e:
            print("ERR list", vid, type(e).__name__, str(e)[:160])
            continue
        langs = {t.language_code: t for t in lst}
        pick = next((t for code in PREF if code in langs for t in [langs[code]]), None)
        if pick is None and lst:
            pick = lst[0]
        if pick is None:
            print("no transcripts", vid)
            continue
        try:
            tr = api.fetch(vid, languages=[pick.language_code])
        except Exception as e:
            print("ERR fetch", vid, pick.language_code, type(e).__name__, str(e)[:160])
            continue
        segs = [{"t": round(float(s.start), 2), "text": s.text} for s in tr.snippets if s.text.strip()]
        out.write_text(json.dumps({"id": vid, "language": pick.language_code,
                                   "generated": bool(getattr(pick, "is_generated", True)),
                                   "segments": segs}, ensure_ascii=False), encoding="utf-8")
        print(f"ok {vid} {pick.language_code} generated={getattr(pick,'is_generated',None)} {len(segs)} segs")


if __name__ == "__main__":
    main()
