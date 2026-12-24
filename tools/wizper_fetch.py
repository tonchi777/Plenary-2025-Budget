#!/usr/bin/env python3
"""Fetch Whisper (Wizper) transcripts for the timecoded Tinio intervention windows.

    python3 tools/wizper_fetch.py            # download + transcribe all clips
    python3 tools/wizper_fetch.py --dry-run  # print the clip plan only
    python3 tools/wizper_fetch.py --workers 4

Plan: the 44 timecoded entries in data/timecodes.json become merged clips per video
part: from 8 s before the recognition to 20 min later (or the next entry's start,
whichever is sooner), merging intervals that overlap or sit within 60 s of each other.

Outputs:
  experiments/wizper-audio/<clip>.webm   (raw audio, not committed)
  data/wizper/<clip>.json                {clip, day, part, part_id, start, end,
                                          entries, chunks:[{t,t_end,text}], text}
Chunks carry ABSOLUTE seconds from the start of the video part.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAP = 1200        # max seconds of audio per clip after the recognition
PRE = 8           # seconds before the recognition
MERGE_GAP = 60    # merge intervals closer than this
LANG = "tl"


def load():
    tc = json.loads((ROOT / "data" / "timecodes.json").read_text(encoding="utf-8"))
    vid = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))
    parts = {}
    for d in vid["days"]:
        for i, p in enumerate(d["parts"]):
            parts[(d["day"], "abc"[i])] = p
    return tc, parts


def plan():
    tc, parts = load()
    by_part = {}
    for n, v in tc.items():
        by_part.setdefault((v["day"], v["part"]), []).append((v["t"], int(n)))
    clips = []
    for (day, letter), pts in sorted(by_part.items()):
        part = parts[(day, letter)]
        pts.sort()
        iv = []  # [start, end, [entries]]
        for i, (t, n) in enumerate(pts):
            nxt = pts[i + 1][0] if i + 1 < len(pts) else part["dur"]
            s = max(0, t - PRE)
            e = min(part["dur"], t + min(nxt - t, CAP))
            if e - t < 30:            # entry squeezed at the very end of the part
                e = min(part["dur"], t + 120)
            if iv and s <= iv[-1][1] + MERGE_GAP:
                iv[-1][1] = max(iv[-1][1], e)
                iv[-1][2].append((t, n))
            else:
                iv.append([s, e, [(t, n)]])
        for s, e, ents in iv:
            cid = f"d{day:02d}{letter}-{int(s)}-{int(e)}"
            clips.append(dict(clip=cid, day=day, part=letter, part_id=part["id"],
                              title=part["title"], start=int(s), end=int(e),
                              entries=[n for _, n in ents],
                              entries_t=[{"n": n, "t": t} for t, n in ents]))
    return clips


def get_transcriber():
    os.environ["FAL_KEY"] = (Path.home() / ".config" / "fal" / "key").read_text().strip()
    import fal_client
    return fal_client


def find_ffmpeg():
    """yt-dlp needs an ffmpeg built with https support; a bare PATH in background runs finds
    a stripped build that fails with 'Protocol not found'. Prefer the Hermes tools build."""
    import glob, shutil
    cands = sorted(glob.glob(str(Path.home() / ".hermes" / "tools" / "ffmpeg*" / "bin" / "ffmpeg")))
    cands.append(shutil.which("ffmpeg"))
    for c in cands:
        if c and Path(c).exists():
            return c
    return None


def download(clip, audio_dir):
    out = audio_dir / f"{clip['clip']}.webm"
    if out.exists() and out.stat().st_size > 50_000:
        return out
    part = out.with_suffix(out.suffix + ".part")
    url = f"https://www.youtube.com/watch?v={clip['part_id']}"
    # NB: --no-warnings makes yt-dlp's ffmpeg call die with "ffmpeg exited with code 8";
    # keep only --no-progress and discard the progress noise ourselves.
    cmd = ["yt-dlp", "--no-progress",
           "-f", "bestaudio[ext=webm]/bestaudio",
           "--download-sections", f"*{clip['start']}-{clip['end']}",
           "-o", str(out), url]
    ff = find_ffmpeg()
    if ff:
        cmd[1:1] = ["--ffmpeg-location", ff]
    r = None
    for attempt in range(1, 5):
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if r.returncode == 0 and out.exists():
            return out
        # 403 / throttling from YouTube: drop the partial file, back off, try again
        p = out.with_suffix(out.suffix + ".part")
        if p.exists():
            p.unlink()
        time.sleep(20 * attempt)
    if r is not None:
        err = (ROOT / "data" / "wizper" / "_errors.log")
        err.parent.mkdir(parents=True, exist_ok=True)
        with open(err, "a", encoding="utf-8") as f:
            f.write(f"== {clip['clip']} rc={r.returncode} cmd={' '.join(cmd)}\n"
                    f"-- stderr --\n{r.stderr[-3000:]}\n-- stdout --\n{(r.stdout or '')[-1000:]}\n")
        raise RuntimeError(f"yt-dlp failed for {clip['clip']} rc={r.returncode}: {r.stderr[-600:]}")
    raise RuntimeError(f"yt-dlp failed for {clip['clip']}")


def transcribe(clip, audio_path, fal_client):
    url = fal_client.upload_file(str(audio_path))
    res = fal_client.subscribe("fal-ai/wizper", arguments={
        "audio_url": url, "task": "transcribe", "language": LANG,
        "chunk_level": "segment", "version": "3",
    }, with_logs=False)
    chunks = []
    for c in res.get("chunks") or []:
        ts = c.get("timestamp") or [None, None]
        if ts[0] is None:
            continue
        chunks.append({"t": round(clip["start"] + ts[0]),
                       "t_end": round(clip["start"] + ts[1]),
                       "text": c.get("text", "").strip()})
    return {
        "clip": clip["clip"], "day": clip["day"], "part": clip["part"],
        "part_id": clip["part_id"], "start": clip["start"], "end": clip["end"],
        "entries": clip["entries"], "entries_t": clip["entries_t"],
        "model": "fal-ai/wizper (Whisper large-v3) version=3 language=" + LANG,
        "text": res.get("text", "").strip(), "chunks": chunks,
    }


def run_one(clip, audio_dir, out_dir, log):
    dst = out_dir / f"{clip['clip']}.json"
    if dst.exists():
        try:
            j = json.loads(dst.read_text(encoding="utf-8"))
            if j.get("chunks"):
                return clip["clip"], "cached", 0.0
        except Exception:
            pass
    t0 = time.time()
    audio = download(clip, audio_dir)
    j = transcribe(clip, audio, get_transcriber())
    dst.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    dt = time.time() - t0
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {clip['clip']} {clip['title']} "
                f"{clip['end']-clip['start']}s -> {len(j['chunks'])} chunks in {dt:.0f}s\n")
    return clip["clip"], f"{len(j['chunks'])} chunks", dt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", default="")
    ap.add_argument("--short", action="store_true", help="testing: cap every clip at 90s from its start")
    a = ap.parse_args()
    clips = plan()
    tot = sum(c["end"] - c["start"] for c in clips)
    if a.only:
        clips = [c for c in clips if a.only in c["clip"]]
    if a.dry_run:
        for c in clips:
            print(f"{c['clip']}  {c['title']}  {c['start']}..{c['end']} "
                  f"({c['end']-c['start']}s) entries={c['entries']}")
        print(f"{len(clips)} clips, {tot/3600:.2f} h audio, est ${tot/3600*0.36:.2f}")
        return
    audio_dir = ROOT / "experiments" / "wizper-audio"
    out_dir = ROOT / "data" / "wizper"
    audio_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / "_progress.log"
    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(run_one, c, audio_dir, out_dir, log): c for c in clips}
        for fut in as_completed(futs):
            c = futs[fut]
            try:
                cid, msg, dt = fut.result()
                done += 1
                print(f"[{done}/{len(clips)}] {cid}: {msg}", flush=True)
            except Exception as e:
                import traceback
                tb = traceback.format_exc()
                print(f"FAIL {c['clip']}: {e}\n{tb}", flush=True)
                with open(out_dir / "_failures.log", "a", encoding="utf-8") as lf:
                    lf.write(f"== {c['clip']}\n{tb}\n")
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
