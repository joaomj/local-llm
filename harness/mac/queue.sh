#!/bin/sh
# Install the pinned mlx-vlm once, then download and run each config in order, one at a time.
# Runs on the Mac, detached (see run.sh queue) or in a terminal.
# Usage: queue.sh <config-id>...
# Log: ~/projects/local-llm/logs/queue.log under run.sh. Lines starting with "QUEUE" mark progress; "QUEUE END" is always last.
cd "$(dirname "$0")/.." || exit 1
mkdir -p ~/projects/local-llm/logs ~/projects/local-llm/results
echo $$ > ~/projects/local-llm/logs/queue.pid
trap 'echo "QUEUE END $(date +%H:%M:%S)"; rm -f ~/projects/local-llm/logs/queue.pid' EXIT
trap 'echo "QUEUE stopped by signal"; kill $child 2>/dev/null; wait $child; exit 1' TERM INT
read -r py version <<EOF2
$(python3 -c "import json, os; r=json.load(open('runtime.json')); print(os.path.expanduser(r['python']), r['mlx_vlm'])")
EOF2
if [ "$("$py" -c 'import mlx_vlm; print(mlx_vlm.__version__)' 2>/dev/null)" != "$version" ]; then
  echo "QUEUE install mlx-vlm $version $(date +%H:%M:%S)"
  venv=$(dirname "$(dirname "$py")")
  uv venv -q --python 3.12 "$venv" && uv pip install -q --python "$py" "mlx-vlm==$version" || { echo "QUEUE install-failed"; exit 1; }
fi
for id in "$@"; do
  read -r repo rev <<EOF2
$(python3 -c "import json; m=json.load(open('configs/$id.json')).get('mlx') or {}; print(m.get('repo', ''), m.get('revision', ''))")
EOF2
  if [ -z "$rev" ]; then
    echo "QUEUE skip $id: no mlx repo and revision in configs/$id.json"
    continue
  fi
  echo "QUEUE download $id $(date +%H:%M:%S)"
  # Files already in the Hugging Face cache are not downloaded again.
  "$(dirname "$py")/hf" download "$repo" --revision "$rev" > /dev/null &
  child=$!
  if ! wait $child; then
    echo "QUEUE download-failed $id"
    continue
  fi
  echo "QUEUE collect $id $(date +%H:%M:%S)"
  python3 -m lleval.collect --config "configs/$id.json" > ~/projects/local-llm/logs/collect-$id-$(date +%Y%m%d-%H%M%S).log 2>&1 &
  child=$!; wait $child
  echo "QUEUE collect-exit $id $?"
done
