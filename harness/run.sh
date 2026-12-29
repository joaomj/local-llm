#!/bin/sh
# Drive runs on the Mac mini from this machine.
#   ./run.sh collect <config-id> [collect args...]   sync code, start one detached run on the Mac (suite v4)
#   ./run.sh collect5 <config-id> [args...]          same, suite v5 Finrod stub (syncs Finrod too)
#   ./run.sh collect6 <config-id> [args...]          suite v6: envisioned environment emulated harness-side
#   ./run.sh queue6 <config-id>... COLLECT_ARGS=...  queue6: like queue5 but COLLECT6=1, session lleval-queue6
#   ./run.sh collect61 <config-id> [args...]         suite v6.1: v6 + measures 1-4
#   ./run.sh queue61 <config-id>... COLLECT_ARGS=... queue61: like queue6 but COLLECT61=1, session lleval-queue61
#   ./run.sh queue5 <config-id>... COLLECT_ARGS=...  queue5: like queue but COLLECT5=1, session lleval-queue5
#   ./run.sh queue <config-id>...                    sync code, download and run each config in order,
#                                                    detached in tmux session lleval-queue on the Mac
#                                                    (closes itself when the queue ends; nohup fallback if no tmux)
#   ./run.sh wait [max-minutes] [regex]              poll the queue every 10 s until it ends, stalls, or dies,
#                                                    or until a new queue log line matches regex
#   ./run.sh status                                  latest run's status and log tail
#   ./run.sh fetch                                   copy all Mac results into ../results
#   ./run.sh stop                                    stop the queue and the running collect; cleanup takes about 90 s
set -eu
MAC=${MAC:?set MAC to the SSH target for the Mac mini, as user@host}
STALL_S=${STALL_S:-600}
cd "$(dirname "$0")"
# Every remote call fails within 20 s instead of hanging. SSH to the Mac always exits 0,
# so remote checks print their answer and the caller reads it; never test a remote exit status.
mac() { timeout 20 ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC" "$@"; }
sync_code() { rsync -a --delete --exclude results --exclude logs --exclude .git ./ "$MAC:projects/local-llm/harness/"; }
sync_finrod() { rsync -a --delete --exclude .venv --exclude .git --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache ../../finrod/ "$MAC:projects/finrod/"; }
case "${1:-}" in
  collect5)
    id=$2; shift 2
    sync_code; sync_finrod
    ts=$(date +%Y%m%d-%H%M%S)
    mac "mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && FINROD_DIR=~/projects/finrod nohup ~/projects/finrod/.venv/bin/python -m lleval.collect5 --config configs/$id.json $* > ~/projects/local-llm/logs/collect-$id-$ts.log 2>&1 < /dev/null & echo started pid \$!"
    echo "log: ~/projects/local-llm/logs/collect-$id-$ts.log on $MAC (Finrod venv must exist there; queue5 creates it)"
    ;;
  queue5)
    shift
    for id in "$@"; do [ -f "configs/$id.json" ] || { echo "no configs/$id.json" >&2; exit 2; }; done
    if [ "$(mac 'kill -0 "$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null)" 2>/dev/null && echo RUNNING')" = RUNNING ]; then
      echo "a queue is already running" >&2; exit 1
    fi
    sync_code; sync_finrod
    cargs=$(printf %s "${COLLECT_ARGS:-}" | sed "s/'/'\\\\''/g")
    mac "export PATH=\$HOME/homebrew/bin:\$PATH; mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && if command -v tmux >/dev/null 2>&1; then tmux kill-session -t lleval-queue5 2>/dev/null; tmux new-session -d -s lleval-queue5 \"COLLECT5=1 COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1\"; else nohup env COLLECT5=1 COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1 < /dev/null & echo started queue pid \$!; fi"
    echo "tmux session lleval-queue5 on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue5)"
    ;;
  collect6)
    id=$2; shift 2
    git -C .. rev-parse HEAD > .harness_rev 2>/dev/null || echo unknown > .harness_rev
    sync_code; sync_finrod
    ts=$(date +%Y%m%d-%H%M%S)
    mac "mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && FINROD_DIR=~/projects/finrod nohup ~/projects/finrod/.venv/bin/python -m lleval.collect6 --config configs/$id.json $* > ~/projects/local-llm/logs/collect-$id-$ts.log 2>&1 < /dev/null & echo started pid \$!"
    echo "log: ~/projects/local-llm/logs/collect-$id-$ts.log on $MAC (Finrod venv must exist there; queue6 creates it)"
    ;;
  queue6)
    shift
    for id in "$@"; do [ -f "configs/$id.json" ] || { echo "no configs/$id.json" >&2; exit 2; }; done
    if [ "$(mac 'kill -0 "$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null)" 2>/dev/null && echo RUNNING')" = RUNNING ]; then
      echo "a queue is already running" >&2; exit 1
    fi
    git -C .. rev-parse HEAD > .harness_rev 2>/dev/null || echo unknown > .harness_rev
    sync_code; sync_finrod
    cargs=$(printf %s "${COLLECT_ARGS:-}" | sed "s/'/'\\\\''/g")
    mac "export PATH=\$HOME/homebrew/bin:\$PATH; mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && if command -v tmux >/dev/null 2>&1; then tmux kill-session -t lleval-queue6 2>/dev/null; tmux new-session -d -s lleval-queue6 \"COLLECT6=1 COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1\"; else nohup env COLLECT6=1 COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1 < /dev/null & echo started queue pid \$!; fi"
    echo "tmux session lleval-queue6 on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue6)"
    ;;
  collect61)
    id=$2; shift 2
    git -C .. rev-parse HEAD > .harness_rev 2>/dev/null || echo unknown > .harness_rev
    sync_code; sync_finrod
    ts=$(date +%Y%m%d-%H%M%S)
    mac "mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && FINROD_DIR=~/projects/finrod nohup ~/projects/finrod/.venv/bin/python -m lleval.collect61 --config configs/$id.json $* > ~/projects/local-llm/logs/collect-$id-$ts.log 2>&1 < /dev/null & echo started pid \$!"
    echo "log: ~/projects/local-llm/logs/collect-$id-$ts.log on $MAC (Finrod venv must exist there; queue61 creates it)"
    ;;
  queue61)
    shift
    for id in "$@"; do [ -f "configs/$id.json" ] || { echo "no configs/$id.json" >&2; exit 2; }; done
    if [ "$(mac 'kill -0 "$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null)" 2>/dev/null && echo RUNNING')" = RUNNING ]; then
      echo "a queue is already running" >&2; exit 1
    fi
    git -C .. rev-parse HEAD > .harness_rev 2>/dev/null || echo unknown > .harness_rev
    sync_code; sync_finrod
    cargs=$(printf %s "${COLLECT_ARGS:-}" | sed "s/'/'\\\\''/g")
    mac "export PATH=\$HOME/homebrew/bin:\$PATH; mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && if command -v tmux >/dev/null 2>&1; then tmux kill-session -t lleval-queue61 2>/dev/null; tmux new-session -d -s lleval-queue61 \"COLLECT61=1 COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1\"; else nohup env COLLECT61=1 COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1 < /dev/null & echo started queue pid \$!; fi"
    echo "tmux session lleval-queue61 on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue61)"
    ;;
  collect)
    id=$2; shift 2
    sync_code
    ts=$(date +%Y%m%d-%H%M%S)
    mac "mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && \
      nohup python3 -m lleval.collect --config configs/$id.json $* > ~/projects/local-llm/logs/collect-$id-$ts.log 2>&1 < /dev/null & echo started pid \$!"
    echo "log: ~/projects/local-llm/logs/collect-$id-$ts.log on $MAC"
    ;;
  queue)
    shift
    for id in "$@"; do [ -f "configs/$id.json" ] || { echo "no configs/$id.json" >&2; exit 2; }; done
    if [ "$(mac 'kill -0 "$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null)" 2>/dev/null && echo RUNNING')" = RUNNING ]; then
      echo "a queue is already running" >&2; exit 1
    fi
    sync_code
    cargs=$(printf %s "${COLLECT_ARGS:-}" | sed "s/'/'\\\\''/g")
    # Run the queue inside a tmux session on the Mac: the run survives ssh drops and stays
    # inspectable (ssh -t $MAC tmux attach -t lleval-queue). The session closes itself when
    # queue.sh exits (output still lands in logs/queue.log). No tmux on the Mac: nohup fallback.
    mac "export PATH=\$HOME/homebrew/bin:\$PATH; mkdir -p ~/projects/local-llm/results ~/projects/local-llm/logs && cd ~/projects/local-llm/harness && \
      if command -v tmux >/dev/null 2>&1; then \
        tmux kill-session -t lleval-queue 2>/dev/null; \
        tmux new-session -d -s lleval-queue \"COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1\"; \
        echo \"started tmux session lleval-queue on $MAC (attach: ssh -t $MAC tmux attach -t lleval-queue)\"; \
      else \
        nohup env COLLECT_ARGS='$cargs' sh mac/queue.sh $* > ~/projects/local-llm/logs/queue.log 2>&1 < /dev/null & echo \"started queue pid \$! (no tmux on Mac; nohup fallback)\"; \
      fi"
    ;;
  wait)
    max_s=$(( ${2:-240} * 60 )); start=$(date +%s); seen=0; last_progress=$start; last_sig=""; first=yes
    while :; do
      sleep 10
      now=$(date +%s)
      out=$(mac sh projects/local-llm/harness/mac/poll.sh 2>&1) || true
      alive=$(echo "$out" | sed -n 1p)
      if [ "$alive" != ALIVE ] && [ "$alive" != DEAD ]; then
        echo "$(date +%H:%M:%S) ssh failed, retrying"
        [ $((now - last_progress)) -gt "$STALL_S" ] && { echo "no contact for ${STALL_S}s" >&2; exit 1; }
        continue
      fi
      sig=$(echo "$out" | sed -n 2,3p | tr '\n' ' '); line=$(echo "$out" | sed -n 4p)
      qlog=$(echo "$out" | sed '1,/^---$/d')
      n=$(echo "$qlog" | grep -c . || true)
      new=""
      [ "$n" -gt "$seen" ] && { new=$(echo "$qlog" | sed -n "$((seen + 1)),\$p"); echo "$new"; seen=$n; }
      [ -n "${3:-}" ] && echo "$new" | grep -qE "$3" && [ "$first" = no ] && { echo "matched: $3"; exit 0; }
      first=no
      [ "$sig" != "$last_sig" ] && { last_sig=$sig; last_progress=$now; }
      echo "$(date +%H:%M:%S) $line"
      echo "$qlog" | grep -q "^QUEUE END" && { echo "queue finished"; exit 0; }
      [ "$alive" = DEAD ] && { echo "queue process is gone without QUEUE END" >&2; exit 1; }
      [ $((now - last_progress)) -gt "$STALL_S" ] && { echo "no progress for ${STALL_S}s" >&2; exit 1; }
      [ $((now - start)) -gt "$max_s" ] && { echo "still running after ${2:-240} min; wait again" >&2; exit 1; }
    done
    ;;
  status)
    mac 'f=$(ls -t ~/projects/local-llm/results/*/*/status.json 2>/dev/null | head -1); [ -n "$f" ] && { echo "$f"; cat "$f"; }; echo; grep "^QUEUE" ~/projects/local-llm/logs/queue.log 2>/dev/null; tail -5 "$(ls -t ~/projects/local-llm/logs/collect-*.log | head -1)"'
    ;;
  fetch)
    rsync -a "$MAC:projects/local-llm/results/" ../results/
    ;;
  stop)
    # The [x] patterns keep pkill from matching this remote shell, whose command line contains the pattern.
    mac 'export PATH="$HOME/homebrew/bin:$PATH"; tmux kill-session -t lleval-queue 2>/dev/null && echo "tmux session lleval-queue closed"; tmux kill-session -t lleval-queue5 2>/dev/null && echo "tmux session lleval-queue5 closed"; tmux kill-session -t lleval-queue6 2>/dev/null && echo "tmux session lleval-queue6 closed"; tmux kill-session -t lleval-queue61 2>/dev/null && echo "tmux session lleval-queue61 closed"
      p=$(cat ~/projects/local-llm/logs/queue.pid 2>/dev/null); [ -n "$p" ] && kill -TERM "$p" 2>/dev/null && echo "queue stopped"
      pkill -TERM -f "[l]leval.collect" && echo "collect stop sent; cleanup takes about 90 s" || echo "no collect running"'
    ;;
  *) echo "usage: $0 collect <id> [args] | collect5 <id> [args] | collect6 <id> [args] | collect61 <id> [args] | queue6 <id>... | queue61 <id>... | queue <id>... | queue5 <id>... | wait [max-min] | status | fetch | stop" >&2; exit 2 ;;
esac
