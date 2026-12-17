#!/bin/sh
# Samples memory every second while the model server runs; kills it before macOS runs out of memory.
# Usage: watchdog.sh <server-pid> <csv> <abort-file> <swap-base-mb> <abort-free-pct> <abort-swap-growth-mb> <abort-pressure-level>
pid=$1 csv=$2 abort=$3 base=$4 min_free=$5 max_growth=$6 max_level=$7
echo "epoch,rss_mb,free_pct,swap_used_mb,pressure_level" > "$csv"
while kill -0 "$pid" 2>/dev/null; do
  rss=$(ps -o rss= -p "$pid" | awk '{printf "%d", $1/1024}')
  free=$(memory_pressure -Q | awk -F': ' '/free percentage/ {sub("%", "", $2); print $2}')
  swap=$(sysctl -n vm.swapusage | awk '{for (i = 1; i <= NF; i++) if ($i == "used") {v = $(i + 2); sub("M", "", v); printf "%d", v}}')
  level=$(sysctl -n kern.memorystatus_vm_pressure_level)
  echo "$(date +%s),$rss,$free,$swap,$level" >> "$csv"
  reason=""
  [ "$free" -lt "$min_free" ] && reason="free memory ${free}% < ${min_free}%"
  [ $((swap - base)) -gt "$max_growth" ] && reason="swap grew $((swap - base)) MB > ${max_growth} MB"
  [ "$level" -ge "$max_level" ] && reason="memory pressure level $level"
  if [ -n "$reason" ]; then
    echo "$reason" > "$abort"
    kill -9 "$pid"
    exit 0
  fi
  sleep 1
done
