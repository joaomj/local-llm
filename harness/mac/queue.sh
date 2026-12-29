#!/bin/sh
# Download each config's weights (pinned MLX snapshot, one GGUF file, or one LiteRT-LM .litertlm file), then run them in order, one at a time.
# The backend follows the config: "mlx" -> pinned mlx-vlm, "gguf" -> llama-server, "litert" -> litert-lm serve (Core AI/ANE).
# Runs on the Mac, detached (see run.sh queue) or in a terminal.
# Usage: queue.sh <config-id>...   (extra collect flags via COLLECT_ARGS, e.g. COLLECT_ARGS="--suite v4 --vibes")
# COLLECT5=1 runs suite v5, COLLECT6=1 suite v6, COLLECT61=1 suite v6.1: Finrod's venv python -m lleval.collect{5,6,61} (Finrod checkout synced by run.sh queue5/queue6/queue61).
# Plain ssh PATH misses the Homebrew tools in ~/homebrew/bin (uv/hf live there); login shells get it, we add it here.
export PATH="$HOME/homebrew/bin:$PATH"
# Log: ~/projects/local-llm/logs/queue.log under run.sh. Lines starting with "QUEUE" mark progress; "QUEUE END" is always last.
cd "$(dirname "$0")/.." || exit 1
mkdir -p ~/projects/local-llm/logs ~/projects/local-llm/results
echo $$ > ~/projects/local-llm/logs/queue.pid
trap 'echo "QUEUE END $(date +%H:%M:%S)"; rm -f ~/projects/local-llm/logs/queue.pid' EXIT
trap 'echo "QUEUE stopped by signal"; kill $child 2>/dev/null; wait $child; exit 1' TERM INT
read -r py version gguf_dir <<EOF2
$(python3 -c "import json, os; r=json.load(open('runtime.json')); print(os.path.expanduser(r['python']), r['mlx_vlm'], os.path.expanduser(r.get('gguf_dir', '~/llm-eval/models')))")
EOF2
if [ "${COLLECT6:-}" = 1 ] || [ "${COLLECT61:-}" = 1 ] || [ "${COLLECT5:-}" = 1 ]; then
  collect_py="$HOME/projects/finrod/.venv/bin/python"
  if ! "$collect_py" -c 'import finrod.core' 2>/dev/null; then
    echo "QUEUE install finrod venv $(date +%H:%M:%S)"
    (cd "$HOME/projects/finrod" && uv sync --frozen -q) || { echo "QUEUE finrod-install-failed"; exit 1; }
  fi
  export FINROD_DIR="$HOME/projects/finrod"
  collect_mod=lleval.collect5
  [ "${COLLECT6:-}" = 1 ] && collect_mod=lleval.collect6
  [ "${COLLECT61:-}" = 1 ] && collect_mod=lleval.collect61
else
  collect_py=python3
  collect_mod=lleval.collect
fi
mlx_ready=0
ensure_mlx() {
  [ "$mlx_ready" = 1 ] && return 0
  if [ "$($py -c 'import mlx_vlm; print(mlx_vlm.__version__)' 2>/dev/null)" != "$version" ]; then
    echo "QUEUE install mlx-vlm $version $(date +%H:%M:%S)"
    venv=$(dirname "$(dirname "$py")")
    uv venv -q --python 3.12 "$venv" && uv pip install -q --python "$py" "mlx-vlm==$version" || { echo "QUEUE install-failed"; exit 1; }
  fi
  mlx_ready=1
}
for id in "$@"; do
  read -r backend repo rev file <<EOF2
$(python3 -c "import json; c=json.load(open('configs/$id.json')); m=c.get('mlx'); g=c.get('gguf'); l=c.get('litert'); print(('mlx '+m['repo']+' '+m['revision']+' -') if m else (('llama '+(g.get('repo') or g['url'].split('/resolve/')[0].replace('https://huggingface.co/',''))+' - '+g['file']) if g else (('litert '+l['repo']+' '+l['revision']+' '+l['file']) if l else ('none - - -'))))")
EOF2
  if [ "$backend" = none ]; then
    echo "QUEUE skip $id: no mlx, gguf, or litert section in configs/$id.json"
    continue
  fi
  echo "QUEUE download $id $(date +%H:%M:%S)"
  if [ "$backend" = mlx ]; then
    ensure_mlx
    # Files already in the Hugging Face cache are not downloaded again.
    "$(dirname "$py")/hf" download "$repo" --revision "$rev" > /dev/null &
  else
    mkdir -p "$gguf_dir"
    hf_bin="$(command -v hf || echo "$(dirname "$py")/hf")"
    if [ "$backend" = litert ]; then
      "$hf_bin" download "$repo" "$file" --revision "$rev" --local-dir "$gguf_dir" > /dev/null &
    else
      "$hf_bin" download "$repo" "$file" --local-dir "$gguf_dir" > /dev/null &
    fi
  fi
  child=$!
  if [ "$backend" = llama ]; then
    # A "draft" section (speculative drafting) is a second GGUF file in the same local dir.
    draft_repo=$(python3 -c "import json; print((json.load(open('configs/$id.json')).get('draft') or {}).get('repo',''))")
    draft_file=$(python3 -c "import json; print((json.load(open('configs/$id.json')).get('draft') or {}).get('file',''))")
    if [ -n "$draft_repo" ]; then
      "$hf_bin" download "$draft_repo" "$draft_file" --local-dir "$gguf_dir" > /dev/null &
      wait $! || echo "QUEUE draft-download-failed $id"
    fi
  fi
  if ! wait $child; then
    echo "QUEUE download-failed $id"
    continue
  fi
  echo "QUEUE collect $id $(date +%H:%M:%S)"
  # Intentional word splitting: COLLECT_ARGS carries flags such as --suite v4 --vibes.
  "$collect_py" -m "$collect_mod" --config "configs/$id.json" $COLLECT_ARGS > ~/projects/local-llm/logs/collect-$id-$(date +%Y%m%d-%H%M%S).log 2>&1 &
  child=$!; wait $child
  echo "QUEUE collect-exit $id $?"
  # Hand memory back before the next model, whatever happened above. Weights stay put.
  sh mac/cleanup.sh || echo "QUEUE memory-cleanup-failed $id"
done
