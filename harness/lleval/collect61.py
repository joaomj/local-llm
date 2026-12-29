"""Run suite v6.1 against one candidate on the Mac mini.

v6.1 = v6's cases and Finrod-stub driving, plus measures 1-4 (scope-free
recall, verbatim user words, tool-call budget + duplicate cache, pinned-
passage retry) switched on by Suite61 in lleval.finrod_stub6. The runners
are v6's (lleval.collect6); this module only swaps the suite and stamps
suite "v6.1" in meta/status, so v6 summaries stay comparable.

    ~/projects/finrod/.venv/bin/python -m lleval.collect61 --config configs/<id>.json
        [--samples N] [--only W01-weather,...] [--run-dir DIR] [--skip-speed]
        [--verbatim] [--deadline S]
"""
import argparse
import asyncio
import json
import pathlib
import signal
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from lleval import collect as v4  # noqa: E402
from lleval.collect6 import (  # noqa: E402
    ROOT, RUNTIME, effective_candidate, harness_rev, log, run_cases6,
    run_speed6, run_vibes6, server_cfg_for,
)
from lleval.finrod_stub6 import RESULTS, Suite61, finrod_rev  # noqa: E402


def on_sigterm(signum, frame):
    raise SystemExit("stopped by SIGTERM")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run-dir")
    ap.add_argument("--only", default="")
    ap.add_argument("--samples", type=int, default=3)
    ap.add_argument("--skip-speed", action="store_true")
    ap.add_argument("--verbatim", action="store_true", help="keep Finrod build_model settings untouched")
    ap.add_argument("--skip-vibes", action="store_true", help="do not record vibes cases (suite/v6.1/vibes.json)")
    ap.add_argument("--deadline", type=int, default=240, help="per-turn deadline seconds (harness guard; Finrod has none)")
    a = ap.parse_args()

    cfg_raw = json.loads((ROOT / a.config).read_text())
    cfg = server_cfg_for(cfg_raw)
    suite = Suite61()
    run_dir = pathlib.Path(a.run_dir) if a.run_dir else RESULTS / cfg["id"] / time.strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    import fcntl, os
    lock = open(RESULTS / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another collect run holds the lock")
    signal.signal(signal.SIGTERM, on_sigterm)
    log("run dir %s (suite v6.1, Finrod stub)" % run_dir)
    v4.write_status(run_dir, state="preflight", config=cfg["id"], pid=os.getpid(), suite="v6.1")
    server = v4.Server(cfg, run_dir)
    try:
        v4.kill_strays()
        model = v4.model_path(cfg)
        base_free = v4.wait_for_memory(v4.MEM["min_free_pct_to_start"], v4.MEM["recover_timeout_s"])
        if server.backend == "mlx":
            version = v4.sh("%s -c 'import mlx_vlm, mlx.core; print(\"mlx-vlm\", mlx_vlm.__version__, \"mlx\", mlx.core.__version__)'" % v4.path(RUNTIME["python"]))
        elif server.backend == "litert":
            version = v4.sh("%s --version 2>&1 | head -1" % v4.path(RUNTIME.get("litert_lm", {}).get("bin", "litert-lm")))
        else:
            version = v4.sh("%s --version 2>&1 | head -1" % RUNTIME.get("llama_server", {}).get("bin", "llama-server"))
        fin = cfg.get("finrod") or {}
        meta = {"config": cfg_raw, "serving_config": cfg, "backend": server.backend, "runtime": RUNTIME,
                "suite": "v6.1", "samples": a.samples, "only": a.only, "verbatim": a.verbatim,
                "deadline_s": a.deadline, "finrod_rev": finrod_rev(),
                "finrod_context_window": fin.get("context_window", 65536),
                "finrod_context_ok": int(fin.get("context_window", 65536)) >= 64000,
                "harness_rev": harness_rev(),
                "start_available_pct": base_free, "start_swap_mb": v4.swap_mb(),
                "mac": v4.sh("sysctl -n machdep.cpu.brand_string hw.memsize; sw_vers -productVersion").split("\n"),
                "server_version": version}
        server.start(model)
        meta["server"] = (server.health() if server.backend == "mlx" else
                          {"models": True, "load_secs": getattr(server, "load_secs", None)} if server.backend == "litert"
                          else {"models": server.llama_ready()})
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=1, default=str))
        v4.write_status(run_dir, state="cases")
        served_name = model if server.backend in ("mlx", "litert") else cfg["id"]
        eff_cfg = effective_candidate(cfg_raw, served_name)
        asyncio.run(run_cases6(suite, eff_cfg, server.url, run_dir, a.samples,
                               set(filter(None, a.only.split(","))), a.deadline, a.verbatim))
        if not a.skip_vibes:
            v4.write_status(run_dir, state="vibes")
            asyncio.run(run_vibes6(suite, eff_cfg, server.url, run_dir, a.samples, a.deadline, a.verbatim))
        if not a.skip_speed:
            v4.write_status(run_dir, state="speed")
            speed = asyncio.run(run_speed6(suite, eff_cfg, server, run_dir, a.verbatim, a.deadline))
            v4.write_status(run_dir, speed=speed)
        v4.write_status(run_dir, state="done")
    except BaseException as e:
        v4.write_status(run_dir, state="failed", error=str(e))
        log("FAILED: %s" % e)
        raise
    finally:
        server.stop()
        v4.write_status(run_dir, memory=v4.memory_summary(run_dir))
        v4.write_status(run_dir, memory_after=v4.release_memory())
        log("cooldown %ds" % RUNTIME["cooldown_s"])
        time.sleep(RUNTIME["cooldown_s"])
        log("finished")


if __name__ == "__main__":
    sys.exit(main())
