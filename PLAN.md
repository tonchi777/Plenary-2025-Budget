# Plan — Plenary interventions (FY 2026 budget deliberations), a new /plenary/ section on laging.pasulong.cc

Sources already verified:
- Journal No. 15, 20th Congress, 1st Regular Session (Sep 23–26, 29, 30; Oct 1, 2, 6–8, 10, 2025), 373 pp.,
  clean text layer, column-aware extraction → `Journal-01611-20250923.txt` (1.46 MB).
  ~55 Tinio headings (36 interpellations, 13 continuations, 2 amendments, 2 objections,
  2 viva-voce votes, 1 manifestation, 1 turno en contra).
- 20 YouTube videos on the official House channel (`UCtGmCfZ4O1zrl9c8BEhGvRg`),
  `20th Congress 1st Regular Session #15 HB No. 4058 FY 2026 General Appropriations Bill Day (N-M)`,
  upload dates matching the 12 Journal dates; 130 h 20 m total; auto-captions exist.

## Steps

1. **Register build** — parse the extracted Journal text by running-head date and ALL-CAPS
   heading; emit one row per Tinio heading with date, day no., type, narrative text (verbatim
   Journal narrative, heads stripped), page span, citation. → `data/register.json`, `.csv`, `.md`.
2. **Video map** — 20 videos ↔ 12 session days, day number → part order, durations; persist
   `data/videos.json`.
3. **Captions** — fetch YouTube auto-captions (paced; retry on 429) for all 20 videos;
   parse VTT (cue start → text). → `data/captions/<id>.json`.
4. **Timecode location** — per entry, find the passage in that day's captions:
   anchor on "Tinio" recognition + distinctive keywords; score and verify; record
   `t=` seconds and the matched caption line, or mark `—` (not located) honestly.
   → `data/entries_timecoded.json`.
5. **Generate pages** — record repo `~/Github/Plenary-2025-Budget`:
   - `tools/site/generate.py` writes into `LagingPasulong/public/plenary/`:
     `index.html` (hub + register table, timecode chips, day links) and
     `day-01.html` … `day-12.html` (notes with chips, transcript tab with search,
     hour jumps, trust note, credit footer) — reusing `templates/hearing.css` / `page.js`
     in the same style as `/barsc-2027/` and `/budget-2027/bicam-day-*.html`.
6. **Site wiring** — homepage card linking `/plenary/`; sitemap rebuild; build (`npm run build`
   = 0 errors); check `dist/plenary/` exists; commit; push `master` → Render auto-deploy.
7. **Verify live** — curl the live URLs (200 + expected text); reconcile counts (entries per
   day, chips, segments) from the data at build time and report.

Honesty gates:
- Numbers (entries, days, chip counts, segments) computed from data in the generator.
- Every timecode is a real caption cue; unlocated entries show `—`, never a guess.
- Transcript labelled ASR; Journal narrative is the authoritative text and cited to the Journal.

## Addendum (24 Dec 2026) — Wizper pass, glossary and descriptive links

Done after the first build, when the transcripts were found to be lossy:

- **Wizper**: the 44 timecoded interventions (merged into 39 clips, cap 20 min, gaps ≤60 s) were
  re-transcribed with fal Wizper (Whisper large-v3, `language=tl`, `chunk_level=segment`,
  `version=3`): 13.3 h audio, ≈US$4.8, 2 workers (~9 min per clip; YouTube 403s on 4+). Output
  `data/wizper/<clip>.json`; the audio itself stays in `experiments/wizper-audio/` (git-ignored).
  Pilot evidence: one 5-min window had 202 YouTube-caption words vs 382 Wizper words; clauses
  were missing from the captions.
- **Glossary**: `data/glossary.json` (153 entries: agencies, programmes, laws, budget and
  parliamentary terms, Members/officers) from the Journal narratives + budget record repos;
  public page `/plenary/glossary.html` with the applied-rules counts table.
- **Corrections**: `data/corrections.json`, 36 context-anchored rules (name only after a
  title/honorific; known agency/programme splits), `tools/apply_corrections.py`; 1,615 caption
  + 173 Wizper substitutions (1,788; numerals never touched). Corrected spans marked on the page
  (dotted, hover = ASR original); raw ASR text retained.
- **Generator**: Wizper chunks replace the caption text inside the windows (tagged "Whisper"),
  captions elsewhere; blocks sorted by `(part letter, t)`.
- **Descriptive links**: `data/subjects.json` gives each of the 57 entries its agency/fund
  (e.g. "DepEd — 2023 Performance-Based Bonus"); used in hub list, day TOC, headings, chips.
- **Rebuild**: `tools/run_pipeline.sh` (Wizper → corrections → pages → sitemap/build).

