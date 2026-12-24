# Plenary-2025-Budget — FY 2026 budget interpellations record

The record behind <https://laging.pasulong.cc/plenary/>: Rep. Antonio L. Tinio's floor
interventions during the FY 2026 General Appropriations Bill (HB 4058) deliberations.

Source: Journal of the House of Representatives, 20th Congress, 1st Regular Session,
Journal No. 15 (23 Sept – 10 Oct 2025) — `source/Journal-01611-20250923.pdf` and its
column-aware text extraction `source/Journal-01611-20250923.txt`.

## Contents

| path | what |
|---|---|
| `data/register.json` `.csv` `.md` | 57 Tinio headings (36 interpellations, 13 continuations, 2 amendments, 2 objections, 2 viva voce, 1 manifestation, 1 turno en contra) with Journal text, pages, citation |
| `data/videos.json` | 12 session days → 20 House channel videos (part ids, durations) |
| `data/captions/*.json` | YouTube auto-caption transcripts per video (fil/en), `{t, text}` segments |
| `data/recog_dedup.json` | recognition clusters (the Chair recognising an interpellator) per day |
| `data/timecodes.json` | row n → day/part/t of the moment Tinio is recognised (44 of 57) |
| `tools/build_register.py` | Journal text → register |
| `tools/fetch_captions_api.py` | youtube-transcript-api fetcher (yt-dlp timedtext was 429) |
| `tools/recognize_tinio.py`, `dedupe_recog.py`, `review_day.py`, `probe.py` | locate + review timecodes |
| `tools/build_timecodes.py` | reviewed mappings → `data/timecodes.json` |
| `tools/site/generate.py` | writes `LagingPasulong/public/plenary/{index,day-01..12}.html` |
| `templates/hearing.css`, `templates/page.html` | shared styling/JS (from Bicam-2027) |

## Rebuild

```
python3 tools/build_register.py
python3 tools/build_timecodes.py
python3 tools/site/generate.py
cd ../LagingPasulong && python3 tools/build_sitemap.py && npm run build
```

## Known limits

- The 13 "(Continuation)" entries have no timecode: they resume the interpellation above; the
  moment is not a fresh recognition.
- Captions are machine ASR (mostly Filipino): names are not reliable ("Tino", "Tinho",
  "Eltinoho"), so they are used only to locate passages.
- Journal No. 15 records no Tinio heading on 7 October 2025 (Day 10).
