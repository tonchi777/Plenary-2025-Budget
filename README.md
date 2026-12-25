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
| `data/wizper/*.json` | Whisper (fal Wizper) transcripts of the 39 merged intervention windows (audio in `experiments/wizper-audio/`, not committed) |
| `data/glossary.json` | glossary: canonical names, agencies, programmes, terms, Members (drives `/plenary/glossary.html`) |
| `data/subjects.json` | agency/fund label per Journal entry, used for descriptive link text |
| `data/interpellations.json` | the 57 Journal headings consolidated into **35 interpellations** (whole → parts) + 3 other floor actions; drives the hub "whole and parts" list and the nested day-page TOC |
| `data/corrections.json` | deterministic, context-anchored ASR correction rules (names after titles; known agency/programme splits) |
| `data/captions_corrected/`, `data/wizper_corrected/` | corrected copies with `\x01orig\x02corrected\x03` spans; the raw ASR stays in `data/captions` / `data/wizper` |
| `data/corrections_report.json` | substitutions per rule, per source |
| `tools/build_register.py` | Journal text → register |
| `tools/fetch_captions_api.py` | youtube-transcript-api fetcher (yt-dlp timedtext was 429) |
| `tools/recognize_tinio.py`, `dedupe_recog.py`, `review_day.py`, `probe.py` | locate + review timecodes |
| `tools/build_timecodes.py` | reviewed mappings → `data/timecodes.json` |
| `tools/wizper_fetch.py` | download the 39 merged intervention windows and transcribe with fal Wizper (Whisper large-v3, `tl`) → `data/wizper/` |
| `tools/mine_terms.py`, `propose_aliases.py`, `probe_terms.py` | helper probes used to build the glossary and the correction list |
| `tools/apply_corrections.py` | apply `data/corrections.json` to the captions and Wizper transcripts; `--audit` prints rule counts + contexts |
| `tools/site/generate.py` | writes `LagingPasulong/public/plenary/{index,day-01..12,glossary}.html` |
| `templates/hearing.css`, `templates/page.html` | shared styling/JS (from Bicam-2027) |

## Rebuild

```
python3 tools/build_register.py
python3 tools/build_timecodes.py
python3 tools/wizper_fetch.py          # cached: skips clips whose data/wizper/<clip>.json exists
python3 tools/apply_corrections.py     # writes captions_corrected, wizper_corrected, report
python3 tools/site/generate.py
cd ../LagingPasulong && python3 tools/build_sitemap.py && npm run build
```

## Transcript method

- **YouTube auto-captions** (`data/captions/`) locate passages but are lossy — a pilot of one
  5-minute window had 202 words against 382 in Whisper, with whole clauses missing. Outside the
  intervention windows the captions remain the transcript (merged into ~2-minute blocks).
- **Wizper** (`data/wizper/`) re-transcribes the 44 timecoded interventions (39 merged windows,
  ~13.3 h of audio, ≈$4.80 at $0.36/h) because the auto-caption drops content there.
- **Corrections** (`data/corrections.json`) are deterministic and context-anchored — a name only
  after a title/honorific, a split or misspelling of a known agency or programme. 36 rules,
  ~1,600 substitutions in the captions; numerals are never touched. Each corrected token is
  marked on the page (dotted, hover shows the ASR original). Glossary: `data/glossary.json`.
- Wizper still mishears names (it wrote "Tino"), so the glossary pass applies on top of it.
- Windows are capped at 20 minutes after the recognition (merged at gaps ≤60 s: 44 chips → 39
  clips). An interpellation that runs past the cap continues in the (corrected) YouTube captions.

## Known limits

- The 13 "(Continuation)" entries have no timecode: they resume the interpellation above; the
  moment is not a fresh recognition.
- Captions are machine ASR (mostly Filipino): names are not reliable ("Tino", "Tinho",
  "Eltinoho"), so they are used only to locate passages.
- Journal No. 15 records no Tinio heading on 7 October 2025 (Day 10).
