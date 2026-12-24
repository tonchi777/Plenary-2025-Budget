#!/usr/bin/env bash
# Rebuild the /plenary/ record end to end.
#
#   tools/run_pipeline.sh              # fetch missing Wizper windows, correct, generate, build site
#   SKIP_WIZPER=1 tools/run_pipeline.sh   # skip the download/transcribe step (use cached data/wizper)
#   SKIP_SITE=1   tools/run_pipeline.sh   # do not run the Astro build in ../LagingPasulong
#
# Notes:
#  - wizper_fetch.py is idempotent: clips whose data/wizper/<clip>.json exists are skipped, and
#    downloaded audio in experiments/wizper-audio/ is reused. Expect ~9 min per 20-min clip on
#    2 workers; the fetch transmits your FAL key from ~/.config/fal/key (≈$4.80 for all 39 clips).
#  - apply_corrections.py rewrites data/captions_corrected/, data/wizper_corrected/ and
#    data/corrections_report.json, then generate.py writes the HTML into LagingPasulong/public/plenary/.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)

if [ "${SKIP_WIZPER:-0}" != "1" ]; then
  # 2 workers: YouTube 403s on 4+ parallel downloads. Needs the venv python with fal_client.
  /home/tonchi/.hermes/hermes-agent/venv/bin/python3 -u tools/wizper_fetch.py --workers 2
else
  echo "SKIP_WIZPER=1: using cached data/wizper/"
fi

python3 tools/apply_corrections.py
python3 tools/site/generate.py

SITE="$ROOT/../LagingPasulong"
if [ "${SKIP_SITE:-0}" != "1" ] && [ -d "$SITE" ]; then
  ( cd "$SITE" && python3 tools/build_sitemap.py && npm run build )
fi

echo
echo "Done. Check before publishing:"
echo "  - grep -c 'class=\"src wiz\"' ../LagingPasulong/public/plenary/day-*.html"
echo "  - no \\x01 left in the generated HTML, all #anchors resolve"
echo "  - commit/push both repos, then curl https://laging.pasulong.cc/plenary/glossary.html"
