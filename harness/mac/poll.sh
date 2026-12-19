#!/bin/sh
# One status sample for `run.sh wait`. Prints, in order:
#   ALIVE or DEAD (the queue process), newest change time among logs and models, total bytes in models,
#   the last line of the newest collect log, "---", then the whole queue log.
cd ~/projects/local-llm || exit 0
models=~/llm-eval/models
p=$(cat logs/queue.pid 2>/dev/null)
if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then echo ALIVE; else echo DEAD; fi
stat -f %m logs/*.log "$models"/* 2>/dev/null | sort -n | tail -1
ls -l "$models" 2>/dev/null | awk '{s += $5} END {print s}'
latest=$(ls -t logs/collect-*.log 2>/dev/null | head -1)
[ -n "$latest" ] && tail -1 "$latest" | cut -c1-120 || echo
echo ---
cat logs/queue.log 2>/dev/null
