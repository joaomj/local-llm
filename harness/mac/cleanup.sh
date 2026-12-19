#!/bin/sh
# Hand the Mac's memory back after a run: stop harness servers, wait for free memory to recover.
# Only processes are touched. Model weights are never deleted here or anywhere in the harness;
# removing weights needs the user's explicit permission.
# Usage: cleanup.sh [port] [min-free-pct] [timeout-s]
port=${1:-8090} min_free=${2:-60} timeout=${3:-180}
pkill -f 'llm-eval/mlx-vlm-.*mlx_vlm.server' 2>/dev/null || true
pkill -f "llama-server.*--port $port" 2>/dev/null || true
slept=0
while [ "$slept" -le "$timeout" ]; do
  free=$(memory_pressure -Q | awk -F': ' '/free percentage/ {sub("%", "", $2); print $2}')
  level=$(sysctl -n kern.memorystatus_vm_pressure_level)
  if [ "${free:-0}" -ge "$min_free" ] && [ "$level" = 1 ]; then
    echo "QUEUE memory-cleaned free=${free}% pressure=${level}"
    exit 0
  fi
  sleep 5
  slept=$((slept + 5))
done
echo "QUEUE memory-cleanup-failed free=${free:-?}% pressure=${level:-?} after ${timeout}s (weights untouched)"
exit 1
