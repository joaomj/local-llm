#!/bin/sh
# Download and run each config in order, one at a time. Runs on the Mac, detached (see run.sh queue).
# Usage: queue.sh <config-id>...
# Log: ~/projects/local-llm/logs/queue.log. Lines starting with "QUEUE" mark progress; "QUEUE END" is always last.
cd "$(dirname "$0")/.." || exit 1
echo $$ > ~/projects/local-llm/logs/queue.pid
trap 'echo "QUEUE END $(date +%H:%M:%S)"; rm -f ~/projects/local-llm/logs/queue.pid' EXIT
trap 'echo "QUEUE stopped by signal"; kill $child 2>/dev/null; wait $child; exit 1' TERM INT
for id in "$@"; do
  read -r url file bytes <<EOF
$(python3 -c "import json; g=json.load(open('configs/$id.json'))['gguf']; print(g['url'], g['file'], g['bytes'])")
EOF
  dest=~/llm-eval/models/$file
  if [ "$(stat -f %z "$dest" 2>/dev/null)" != "$bytes" ]; then
    echo "QUEUE download $id $(date +%H:%M:%S)"
    # Abort a stalled transfer (under 100 kB/s for 60 s) and resume it, up to 5 times.
    curl -sS -L --fail -C - --retry 5 --retry-all-errors --speed-limit 100000 --speed-time 60 -o "$dest" "$url" &
    child=$!; wait $child
    if [ "$(stat -f %z "$dest" 2>/dev/null)" != "$bytes" ]; then
      echo "QUEUE download-failed $id"
      continue
    fi
  fi
  echo "QUEUE collect $id $(date +%H:%M:%S)"
  python3 -m lleval.collect --config "configs/$id.json" > ~/projects/local-llm/logs/collect-$id-$(date +%Y%m%d-%H%M%S).log 2>&1 &
  child=$!; wait $child
  echo "QUEUE collect-exit $id $?"
done
