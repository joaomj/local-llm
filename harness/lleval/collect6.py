"""Run suite v6 (the Finrod stub) against one candidate on the Mac mini.

    ~/projects/finrod/.venv/bin/python -m lleval.collect6 --config configs/<id>.json
        [--samples N] [--only W01-weather,...] [--run-dir DIR] [--skip-speed]
        [--verbatim] [--deadline S]

Server lifecycle, memory watchdog and memory hand-back are reused from
lleval.collect (v4): this module only replaces how cases are driven --
through a real Finrod Core (lleval.finrod_stub6 (the v6 envisioned-environment stub)) instead of raw requests.
Run with Finrod's venv python from the harness directory, FINROD_DIR set
or a sibling finrod checkout present.
"""
import argparse
import asyncio
import copy
import fcntl
import json
import os
import pathlib
import signal
import statistics
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from lleval import collect as v4  # noqa: E402
from lleval.finrod_stub6 import (  # noqa: E402
    RESULTS, Suite6, finrod_rev, make_stub_core, run_case,
)

ROOT = v4.ROOT
RUNTIME = v4.RUNTIME


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def server_cfg_for(cfg):
    """Candidate config adjusted for Finrod's minimum context: serve at the
    candidate's declared context (at least the 64k Finrod requires to load
    a context_tokens setting), never silently at v4's 32k."""
    cfg = copy.deepcopy(cfg)
    fin = cfg.get("finrod") or {}
    ctx = int(fin.get("context_window", 65536))
    cfg["ctx_size"] = ctx
    if cfg.get("mlx"):
        # drop any existing --max-kv-size (and its value), then set ours
        cleaned = []
        skip = False
        for a in cfg.get("server_args", []):
            if skip:
                skip = False
                continue
            if a == "--max-kv-size":
                skip = True
                continue
            cleaned.append(a)
        cfg["server_args"] = cleaned + ["--max-kv-size", str(ctx)]
    if cfg.get("litert"):
        cfg["litert"] = dict(cfg["litert"], max_num_tokens=ctx)
    return cfg


def effective_candidate(cfg_raw, served_name):
    """Finrod sends config.model as the OpenAI model name. MLX and LiteRT
    serve under the loaded snapshot/file path; llama-server serves under
    the config alias. Sampling/finrod sections carry over unchanged."""
    eff = copy.deepcopy(cfg_raw)
    eff["id"] = served_name
    return eff


async def run_cases6(suite, cfg, server_url, run_dir, samples, only, deadline_s, verbatim):
    out = run_dir / "cases.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if not r.get("error"):
                    done.add((r["case"], r["sample"]))
    cases = [c for c in suite.cases if not only or c["id"] in only]
    total = len(cases) * samples
    for sample in range(samples):
        for case in cases:
            if (case["id"], sample) in done:
                continue
            t0 = time.time()
            try:
                record = await run_case(suite, case, cfg, base_url=server_url + "/v1",
                                        seed=1000 + sample, verbatim=verbatim, deadline_s=deadline_s)
                record["sample"] = sample
                record["secs"] = round(time.time() - t0, 1)
                # tool call args may hold non-JSON values; freeze as text
                record["tool_calls"] = [[n, a if isinstance(a, (dict, str)) else str(a)] for n, a in record["tool_calls"]]
                for t in record["turns"]:
                    t["tool_calls"] = [[n, a if isinstance(a, (dict, str)) else str(a)] for n, a in t.get("tool_calls") or []]
                record["backend_calls"] = [[n, a] for n, a in record.get("backend_calls") or []]
            except Exception as exc:  # one case must not kill the run
                log("case %s sample %d: ERROR %s (continuing)" % (case["id"], sample, type(exc).__name__))
                record = {"case": case["id"], "group": case.get("group", "?"), "sample": sample,
                          "error": "%s: %s" % (type(exc).__name__, str(exc)[:300]), "turns": [],
                          "checks": {"non_empty_reply": False}, "tool_calls": [], "secs": round(time.time() - t0, 1)}
            with open(out, "a") as fh:
                fh.write(json.dumps(record, default=str) + "\n")
            done.add((case["id"], sample))
            log("case %s sample %d: %.1fs %s (%d/%d)" % (
                case["id"], sample, record["secs"],
                "ok" if all(record["checks"].values()) else "FAIL " + ",".join(k for k, v in record["checks"].items() if not v),
                len(done), total))



def harness_rev():
    """Harness revision for provenance: run.sh stamps .harness_rev before sync
    (the Mac copy has no .git); locally, ask git."""
    stamp = ROOT / ".harness_rev"
    if stamp.exists():
        return stamp.read_text().strip() or "unknown"
    try:
        import subprocess
        out = subprocess.run(["git", "-C", str(ROOT.parent), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        return out or "unknown"
    except Exception:
        return "unknown"


async def run_vibes6(suite, cfg, server_url, run_dir, samples, deadline_s, verbatim):
    """Record vibes cases (suite/v6/vibes.json) exactly like ordinary cases;
    judging is lleval.vibes. Rows carry a transcript in the v4 vibes shape."""
    vibes = json.loads((suite.dir / "vibes.json").read_text()) if (suite.dir / "vibes.json").exists() else []
    if not vibes:
        return
    out = run_dir / "vibes.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if not r.get("error"):
                    done.add((r["case"], r["sample"]))
    for sample in range(samples):
        for vc in vibes:
            if (vc["id"], sample) in done:
                continue
            t0 = time.time()
            case = {"id": vc["id"], "group": "V", "turns": [{"text": t} for t in vc["turns"]], "checks": {}}
            try:
                record = await run_case(suite, case, cfg, base_url=server_url + "/v1",
                                        seed=2000 + sample, verbatim=verbatim, deadline_s=deadline_s)
                transcript = []
                for turn_text, tr in zip(vc["turns"], record["turns"]):
                    transcript.append({"role": "user", "content": turn_text})
                    transcript.append({"role": "assistant", "content": tr.get("delivered", "")})
                row = {"case": vc["id"], "sample": sample, "secs": round(time.time() - t0, 1),
                       "transcript": transcript, "stats": {"usages": record.get("usages")}}
            except Exception as exc:  # one vibes case must not kill the run
                log("vibes %s sample %d: ERROR %s (continuing)" % (vc["id"], sample, type(exc).__name__))
                row = {"case": vc["id"], "sample": sample, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300]),
                       "secs": round(time.time() - t0, 1), "transcript": []}
            with open(out, "a") as fh:
                fh.write(json.dumps(row, default=str) + "\n")
            done.add((vc["id"], sample))
            log("vibes %s sample %d: %.1fs" % (vc["id"], sample, row["secs"]))


async def _submit_timed(suite, cfg, server_url, case, text, seed, verbatim, deadline_s, seed_store=None):
    core, rec, voice, exa, memory, library = await make_stub_core(
        suite, case, cfg, base_url=server_url + "/v1", seed=seed, verbatim=verbatim)
    try:
        if seed_store:
            for m in seed_store:
                if m["role"] == "user":
                    core.store.append_user(m["content"])
                else:
                    core.store.append_assistant(m["content"])
        t0 = time.time()
        await asyncio.wait_for(core.submit_text(text), deadline_s)
        secs = round(time.time() - t0, 2)
        out_tokens = sum((o or 0) for _, o in rec.usages)
        in_tokens = sum((i or 0) for i, _ in rec.usages)
        return {"secs": secs, "prompt_tokens": in_tokens, "output_tokens": out_tokens,
                "tok_per_s": round(out_tokens / secs, 1) if secs and out_tokens else None}
    finally:
        await core.close()


async def run_speed6(suite, cfg, server, run_dir, verbatim, deadline_s):
    """Speed through Finrod itself: wall time of a real exchange plus the
    tokens Finrod's model reported. Cold is approximated with the same
    cache-reset tricks v4 used (mlx cache reset endpoint; llama/litert
    one-token reset request via the v4 server helper), then measured
    through Core."""
    sp = suite.speed
    rows = []
    search_case = {"tools": {"web_search": sp["search_fixture"]}}

    async def measure(name, rep, case, text, seed_store=None):
        server.check_alive()
        r = await _submit_timed(suite, cfg, server.url, case, text, seed=1, verbatim=verbatim,
                                deadline_s=deadline_s, seed_store=seed_store)
        r.update({"scenario": name, "repeat": rep})
        rows.append(r)
        log("speed %s #%d: %.2fs in=%s out=%s (%.1f tok/s)" % (
            name, rep, r["secs"], r["prompt_tokens"], r["output_tokens"], r["tok_per_s"] or 0))
        return r

    def priming(cache):
        # best-effort cache reset/prime through the v4 request path
        try:
            server.complete([{"role": "user", "content": "hi"}], tools=None, seed=1, max_tokens=1, cache=cache)
        except Exception:
            pass

    for rep in range(sp["repeats"]):
        priming(False)
        await measure("cold", rep, {}, sp["cold_prompt"])
        priming(True)
        await measure("warm", rep, {}, sp["warm_followup"])
        await measure("after_search", rep, search_case, sp["search_question"])
        history = json.loads(suite.fixture(sp["long_history"]))
        priming(False)
        await measure("long_cold", rep, {}, sp["long_followup"], seed_store=history)
        await measure("long_warm", rep, {}, sp["long_followup"], seed_store=history)
    (run_dir / "speed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    summary = {}
    for name in sorted({r["scenario"] for r in rows}):
        rs = [r for r in rows if r["scenario"] == name]
        summary[name] = {k: statistics.median([r[k] for r in rs if r.get(k) is not None])
                         for k in ("prompt_tokens", "secs", "tok_per_s") if any(r.get(k) is not None for r in rs)}
    return summary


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
    ap.add_argument("--skip-vibes", action="store_true", help="do not record vibes cases (suite/v6/vibes.json)")
    ap.add_argument("--deadline", type=int, default=240, help="per-turn deadline seconds (harness guard; Finrod has none)")
    a = ap.parse_args()

    cfg_raw = json.loads((ROOT / a.config).read_text())
    cfg = server_cfg_for(cfg_raw)
    suite = Suite6()
    run_dir = pathlib.Path(a.run_dir) if a.run_dir else RESULTS / cfg["id"] / time.strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    lock = open(RESULTS / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another collect run holds the lock")
    signal.signal(signal.SIGTERM, on_sigterm)
    log("run dir %s (suite v6, Finrod stub)" % run_dir)
    v4.write_status(run_dir, state="preflight", config=cfg["id"], pid=os.getpid(), suite="v6")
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
                "suite": "v6", "samples": a.samples, "only": a.only, "verbatim": a.verbatim,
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
