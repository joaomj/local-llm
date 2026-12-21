#!/bin/sh
# Run ONE candidate end to end: sync, queue it on the Mac mini in tmux session lleval-queue
# (closes when the queue ends; survives local ssh drops), wait, fetch results, report.
#
#   ./run_one.sh CONFIG_ID [extra collect flags...]
#   ./run_one.sh lfm3-1.7b-mlx-4bit
#   ./run_one.sh muse-glimmer-15-30b-uncensored-iq2_xxs --samples 1
#   ./run_one.sh lfm3-1.7b-mlx-4bit --vibes          # also record vibes cases
#
# Defaults: suite v3 only (neutral tools: web search, emulated memory search, conversation,
# hallucination checks), 4 tool steps and 240 s per turn at most. Vibes recording is separate
# because it costs generation time and tokens: pass --vibes to ./run_one.sh to record it,
# e.g. ./run_one.sh CONFIG_ID --vibes (judging afterwards is lleval.vibes, also separate).
# Weights are only downloaded, never deleted. The Mac's memory is handed back after the run
# (see mac/cleanup.sh and memory_after in the run's status.json). Re-running is safe:
# downloads are skipped when present, and a resumed run dir skips finished cases.
set -eu
[ $# -ge 1 ] || { echo "usage: $0 CONFIG_ID [collect args...]" >&2; exit 2; }
id=$1; shift
cd "$(dirname "$0")"
: "${MAC:?set MAC to the SSH target for the Mac mini, as user@host}"
export MAC
[ -f "configs/$id.json" ] || { echo "no configs/$id.json" >&2; exit 2; }
# Local interruption does not stop the Mac run: it continues in tmux; reattach to watch or let it finish.
trap 'echo "interrupted locally; the run continues in tmux session lleval-queue on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue)" >&2; exit 130' INT TERM

COLLECT_ARGS="--suite v3 --skip-vibes $*"
export COLLECT_ARGS
echo "== queue $id on the Mac mini in tmux lleval-queue (collect: $COLLECT_ARGS)"
./run.sh queue "$id"

echo "== waiting"
./run.sh wait 240 || true

echo "== fetching results"
./run.sh fetch || true

latest=$(ls -td ../results/"$id"/*/ 2>/dev/null | head -1 || true)
if [ -z "$latest" ]; then
  echo "FAILED: no results fetched for $id; see queue/collect logs on the Mac (run.sh status)" >&2
  exit 1
fi
echo "== report for $latest"
python3 -m lleval.report "$latest" || true

set +e  # the status check below must not abort before the tmux cleanup/attach note
python3 - "$latest" "$id" <<'PYEOF'
import json, pathlib, sys
run_dir, model = pathlib.Path(sys.argv[1]), sys.argv[2]
status = json.loads((run_dir / "status.json").read_text()) if (run_dir / "status.json").exists() else {}
print("state:", status.get("state"), "| memory after run:", status.get("memory_after"))
if status.get("state") != "done":
    print("FAILED: run did not finish;", status.get("error"), "(partial results kept; rerun to resume)", file=sys.stderr)
    sys.exit(1)
print("done:", model, "in", run_dir)
PYEOF
rc=$?
# The run ended (tmux normally closed itself when queue.sh exited): close the session explicitly
# if anything is left, so no stale session survives into the next run. On failure, leave a
# still-running session alone and say how to reattach instead of killing the user's run.
if [ "$rc" -eq 0 ]; then
  ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "export PATH=\$HOME/homebrew/bin:\$PATH; tmux kill-session -t lleval-queue 2>/dev/null; true"
  echo "tmux session lleval-queue closed on $MAC"
else
  # Queue finished but the run failed: the tmux pane is dead (session may linger via remain-on-exit), so close it.
  # Queue still alive (wait timed out): leave the session running and say how to reattach.
  if ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "p=\$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null); [ -n \"\$p\" ] && kill -0 \"\$p\" 2>/dev/null"; then
    echo "run did not finish; tmux session lleval-queue is still running on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue)" >&2
  else
    ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "export PATH=\$HOME/homebrew/bin:\$PATH; tmux kill-session -t lleval-queue 2>/dev/null; true"
    echo "run did not finish; tmux session lleval-queue closed on $MAC" >&2
  fi
fi
exit "$rc"
