#!/bin/sh
# Run ONE candidate end to end on suite v6.1 (the Finrod stub): sync harness + Finrod,
# queue it on the Mac mini in tmux session lleval-queue61, wait, fetch results, report.
#
#   ./run61.sh CONFIG_ID [extra collect flags...]
#   ./run61.sh lfm3-1.7b-mlx-4bit
#   ./run61.sh lfm3-1.7b-mlx-4bit --samples 1
#
# Defaults: suite v6.1 (a real Finrod Core over fixture backends; see suite/v6.1/README.md),
# 240 s per turn at most. v6.1 emulates the Finrod-side budget: after 6 tool calls in a
# turn tools are withdrawn and the model must answer (measure 3).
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
trap 'echo "interrupted locally; the run continues in tmux session lleval-queue61 on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue61)" >&2; exit 130' INT TERM

COLLECT_ARGS="$*"
export COLLECT_ARGS
echo "== queue61 $id on the Mac mini in tmux lleval-queue61 (collect61: $COLLECT_ARGS)"
./run.sh queue61 "$id"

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
FINROD_DIR=../../finrod ~/projects/finrod/.venv/bin/python -m lleval.report61 "$latest" 2>/dev/null || python3 -m lleval.report61 "$latest" || true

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
  ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "export PATH=\$HOME/homebrew/bin:\$PATH; tmux kill-session -t lleval-queue61 2>/dev/null; true"
  echo "tmux session lleval-queue61 closed on $MAC"
else
  # Queue finished but the run failed: the tmux pane is dead (session may linger via remain-on-exit), so close it.
  # Queue still alive (wait timed out): leave the session running and say how to reattach.
  if ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "p=\$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null); [ -n \"\$p\" ] && kill -0 \"\$p\" 2>/dev/null"; then
    echo "run did not finish; tmux session lleval-queue61 is still running on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue61)" >&2
  else
    ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "export PATH=\$HOME/homebrew/bin:\$PATH; tmux kill-session -t lleval-queue61 2>/dev/null; true"
    echo "run did not finish; tmux session lleval-queue61 closed on $MAC" >&2
  fi
fi
exit "$rc"
