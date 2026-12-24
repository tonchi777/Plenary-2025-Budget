#!/bin/bash
# Caption fetcher, steady pace: one video at a time, retry the same id until it lands.
# YouTube's timedtext endpoint answers 429 when requests come back-to-back; ~75 s spacing works.
set -u
OUT=/home/tonchi/Github/Plenary-2025-Budget/captions
mkdir -p "$OUT"
IDS="INJomHckq1Y HqgtsNFGEh8 zmbsarIFiXs wGNxVmu7HJM 9Q8zQd9qayM q8Js4lBycx0 bFDxqQFqsgo k24LC5Qo3YI 6DmiKO0JNLU QLT9PCfu1uQ eAJN0nRkvyU l6LWQUBwcIs n-FefpvxNHY Kao6p3d78vA lsEhrQJocAI OIy0FDtNI0E 1KUL9vLENfg mWogoZYgvbM"
for id in $IDS; do
  n=0
  while [ ! -s "$OUT/$id.en.vtt" ]; do
    n=$((n+1))
    yt-dlp --skip-download --no-warnings --write-auto-subs --sub-langs "en" --sub-format vtt \
      -o "$OUT/%(id)s.%(ext)s" "https://www.youtube.com/watch?v=$id" >/dev/null 2>&1
    if [ -s "$OUT/$id.en.vtt" ]; then echo "ok $id (attempt $n)"; break; fi
    echo "  429 $id attempt $n"
    sleep 75
    [ "$n" -gt 25 ] && break
  done
done
echo "CAPTIONS DONE: $(ls $OUT/*.en.vtt 2>/dev/null | wc -l) files"
