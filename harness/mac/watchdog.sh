#!/bin/sh
# Samples memory every second while the model server runs; kills it before macOS runs out of memory.
# Usage: watchdog.sh <server-pid> <csv> <abort-file> <swap-base-mb> <abort-available-pct> <abort-swap-growth-mb> <abort-pressure-level>
# "Available" is the "System-wide memory free percentage" memory_pressure itself reports
# (system accounting; the old (free + inactive)/total formula understated it on machines with
# a large active file cache). The same parse runs in lleval/collect.py available_pct(); keep in step.
# The available floor is disabled at 0: under a big mmap'd model the free percentage collapses
# (touched pages are active, the rest sits in the compressor) while swap stays at zero, because
# file-backed pages are cheap to evict. Pressure level and swap growth are the real backstops.
pid=$1 csv=$2 abort=$3 base=$4 min_avail=$5 max_growth=$6 max_level=$7
echo "epoch,rss_mb,available_pct,swap_used_mb,pressure_level" > "$csv"
while kill -0 "$pid" 2>/dev/null; do
  rss=$(ps -o rss= -p "$pid" | awk '{printf "%d", $1/1024}')
  avail=$(memory_pressure | awk '/^System-wide memory free percentage:/ {sub(/%/, "", $NF); printf "%d", $NF}')
  swap=$(sysctl -n vm.swapusage | awk '{for (i = 1; i <= NF; i++) if ($i == "used") {v = $(i + 2); sub("M", "", v); printf "%d", v}}')
  level=$(sysctl -n kern.memorystatus_vm_pressure_level)
  echo "$(date +%s),$rss,$avail,$swap,$level" >> "$csv"
  reason=""
  [ "$min_avail" -gt 0 ] && [ "$avail" -lt "$min_avail" ] && reason="available memory ${avail}% < ${min_avail}%"
  [ $((swap - base)) -gt "$max_growth" ] && reason="swap grew $((swap - base)) MB > ${max_growth} MB"
  [ "$level" -ge "$max_level" ] && reason="memory pressure level $level"
  if [ -n "$reason" ]; then
    echo "$reason" > "$abort"
    kill -9 "$pid"
    exit 0
  fi
  sleep 1
done
