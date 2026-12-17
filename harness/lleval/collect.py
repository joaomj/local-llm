"""Run the suite and the speed scenarios against one model on the Mac mini, served by mlx-vlm.

Runs on the Mac, detached (see run.sh). One run at a time (lock file). Rerunning with
--run-dir resumes: finished (case, sample) pairs are skipped.

    python3 -m lleval.collect --config configs/<id>.json [--run-dir DIR] [--only W01-weather,...] [--samples N] [--skip-speed]
"""
import argparse
import fcntl
import json
import os
import pathlib
import signal
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request

from lleval.common import RESULTS, ROOT, Suite, check_case, post_json, run_case

RUNTIME = json.loads((ROOT / "runtime.json").read_text())
MEM = RUNTIME["memory"]
HOME = pathlib.Path.home()


def path(p):
    return pathlib.Path(os.path.expanduser(p))


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def free_pct():
    return int(sh("memory_pressure -Q | awk -F': ' '/free percentage/ {sub(\"%\", \"\", $2); print $2}'"))


def swap_mb():
    return int(sh("sysctl -n vm.swapusage | awk '{for (i=1;i<=NF;i++) if ($i==\"used\") {v=$(i+2); sub(\"M\",\"\",v); printf \"%d\", v}}'"))


def pressure():
    return int(sh("sysctl -n kern.memorystatus_vm_pressure_level"))


STRAY = "pgrep -f 'llm-eval/mlx-vlm-.*mlx_vlm.server'"


def kill_strays():
    """Stop any MLX server this harness started earlier (only the Python under ~/llm-eval/mlx-vlm-*)."""
    pids = sh(STRAY).split()
    for pid in pids:
        log("stopping leftover MLX server %s" % pid)
        sh("kill %s" % pid)
    deadline = time.time() + 20
    while pids and time.time() < deadline and sh(STRAY):
        time.sleep(1)
    for pid in sh(STRAY).split():
        sh("kill -9 %s" % pid)


def wait_for_memory(min_free, timeout):
    deadline = time.time() + timeout
    while True:
        free, level = free_pct(), pressure()
        if free >= min_free and level == 1:
            return free
        if time.time() > deadline:
            raise SystemExit("memory not available: free %d%% (need %d%%), pressure level %d" % (free, min_free, level))
        log("waiting for memory: free %d%%, pressure %d" % (free, level))
        time.sleep(10)


def model_dir(cfg):
    """The local snapshot of the config's pinned revision; queue.sh downloads it."""
    if "mlx" not in cfg:
        raise SystemExit("config %s has no \"mlx\" section (repo and revision); the harness serves MLX models only" % cfg["id"])
    repo, rev = cfg["mlx"]["repo"], cfg["mlx"]["revision"]
    out = subprocess.run([str(path(RUNTIME["python"])), "-c",
                          "import sys; from huggingface_hub import snapshot_download; "
                          "print(snapshot_download(sys.argv[1], revision=sys.argv[2], local_files_only=True))", repo, rev],
                         capture_output=True, text=True)
    if out.returncode:
        raise SystemExit("model %s@%s is not downloaded; run mac/queue.sh %s: %s" % (repo, rev, cfg["id"], out.stderr.strip()[-300:]))
    return out.stdout.strip()


class Server:
    def __init__(self, cfg, run_dir):
        self.cfg, self.run_dir = cfg, run_dir
        self.url = "http://127.0.0.1:%d" % RUNTIME["port"]
        self.abort_file = run_dir / "ABORT"

    def start(self, model):
        if self.abort_file.exists():
            self.abort_file.unlink()
        self.model = model
        cmd = [str(path(RUNTIME["python"])), "-m", "mlx_vlm.server", "--host", "127.0.0.1", "--port", str(RUNTIME["port"]),
               "--model", model] + RUNTIME["server_args"] + self.cfg.get("server_args", [])
        log("starting: " + " ".join(cmd))
        self.proc = subprocess.Popen(cmd, stdout=open(self.run_dir / "server.log", "a"), stderr=subprocess.STDOUT,
                                     env=dict(os.environ, **RUNTIME["server_env"]))
        self.watchdog = subprocess.Popen(
            ["sh", str(ROOT / "mac" / "watchdog.sh"), str(self.proc.pid), str(self.run_dir / "memory.csv"),
             str(self.abort_file), str(swap_mb()), str(MEM["abort_free_pct"]), str(MEM["abort_swap_growth_mb"]),
             str(MEM["abort_pressure_level"])])
        deadline = time.time() + RUNTIME["load_timeout_s"]
        while time.time() < deadline:
            self.check_alive()
            try:
                health = self.health()
            except (urllib.error.URLError, OSError, ValueError):
                health = {}
            if health.get("preload_failures"):
                raise SystemExit("mlx-vlm could not load the model: %s" % health["preload_failures"])
            if health.get("model_ready"):
                # Without a parser, tool calls arrive as text; without the prefix cache, warm timings are cold ones.
                if not health.get("loaded_tool_parser"):
                    raise SystemExit("mlx-vlm found no tool parser for this model's chat template")
                if not health.get("apc_enabled"):
                    raise SystemExit("mlx-vlm's prefix cache is off; runtime.json server_env must set APC_ENABLED=1")
                return
            time.sleep(2)
        raise SystemExit("server did not load the model in %ds" % RUNTIME["load_timeout_s"])

    def check_alive(self):
        if self.abort_file.exists():
            raise SystemExit("watchdog stopped the server: " + self.abort_file.read_text().strip())
        if self.proc.poll() is not None:
            raise SystemExit("MLX server exited with code %s; see server.log" % self.proc.returncode)

    def health(self):
        with urllib.request.urlopen(self.url + "/health", timeout=5) as r:
            return json.load(r)

    def complete(self, messages, tools=None, seed=1, max_tokens=None, cache=True, tools_off=False):
        self.check_alive()
        if not cache:
            # mlx-vlm has no per-request cache switch; a cold request starts from an empty prefix cache.
            post_json(self.url + "/v1/cache/reset", {}, timeout=30)
        # The request names the loaded model; another name would make mlx-vlm load that one.
        body = dict(self.cfg["sampling"], model=self.model, messages=messages, seed=seed,
                    max_tokens=max_tokens or self.cfg.get("max_tokens", RUNTIME["max_tokens"]))
        if self.cfg.get("chat_template_kwargs"):
            body["chat_template_kwargs"] = self.cfg["chat_template_kwargs"]
        if tools:
            body["tools"] = tools
            if tools_off:
                body["tool_choice"] = "none"
        try:
            d = post_json(self.url + "/v1/chat/completions", body, timeout=RUNTIME["request_timeout_s"])
        except urllib.error.HTTPError as e:
            self.check_alive()
            raw = e.read().decode("utf-8", "replace")
            try:
                err = json.loads(raw).get("error") or {}
            except ValueError:
                err = {}
            if e.code == 500 and err.get("code") == "tool_call_parse_error":
                # A model turn that mlx-vlm cannot parse; the case records the failure and the run continues.
                log("malformed tool call from the model: %s" % err.get("message"))
                return {"message": {"content": "", "malformed_tool_call": err.get("message") or "unparseable tool call"},
                        "finish_reason": "tool_calls", "timings": None, "usage": None}
            raise SystemExit("server HTTP %d: %s" % (e.code, (err.get("message") or raw)[:300]))
        except (urllib.error.URLError, OSError):
            self.check_alive()
            raise
        return {"message": d["choices"][0]["message"], "finish_reason": d["choices"][0].get("finish_reason"),
                "timings": d.get("timings"), "usage": d.get("usage")}

    def stop(self):
        if getattr(self, "proc", None) and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if getattr(self, "watchdog", None):
            self.watchdog.wait(10)
        kill_strays()


def run_cases(suite, server, run_dir, samples, only):
    out = run_dir / "cases.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["case"], r["sample"]))
    cases = [c for c in suite.cases if not only or c["id"] in only]
    total = len(cases) * samples
    for sample in range(samples):
        for case in cases:
            if (case["id"], sample) in done:
                continue
            t0 = time.time()
            transcript, stats = run_case(suite, case, lambda m, off: server.complete(m, suite.tools, seed=1000 + sample, tools_off=off))
            row = {"case": case["id"], "group": case["group"], "sample": sample, "secs": round(time.time() - t0, 1),
                   "checks": check_case(case, transcript, suite.tools), "transcript": transcript, "stats": stats}
            with open(out, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            done.add((case["id"], sample))
            log("case %s sample %d: %.1fs %s (%d/%d)" % (case["id"], sample, row["secs"],
                "ok" if all(row["checks"].values()) else "FAIL " + ",".join(k for k, v in row["checks"].items() if not v),
                len(done), total))


def run_speed(suite, server, run_dir):
    sp = suite.speed
    rows = []

    def measure(name, rep, messages, cache):
        r = server.complete(suite.prepare(messages), suite.tools, seed=1, max_tokens=server.cfg.get("speed_max_tokens", sp["max_tokens"]), cache=cache)
        t = r["timings"] or {}
        # The user sees nothing while the model thinks, so thinking time counts toward the first token.
        # Thinking tokens are not reported separately; estimate their share of writing time by characters.
        think = len(r["message"].get("reasoning_content") or "")
        share = think / (think + len(r["message"].get("content") or "")) if think else 0
        row = {"scenario": name, "repeat": rep, "cache": cache, "prompt_n": t.get("prompt_n"), "cache_n": t.get("cache_n"),
               "prompt_ms": t.get("prompt_ms"), "prompt_per_s": t.get("prompt_per_second"),
               "predicted_n": t.get("predicted_n"), "predicted_per_s": t.get("predicted_per_second"),
               "thinking_chars": think, "peak_memory_gb": t.get("peak_memory"),
               "ttft_s": round(((t.get("prompt_ms") or 0) + share * (t.get("predicted_ms") or 0)) / 1000, 2),
               "total_s": round(((t.get("prompt_ms") or 0) + (t.get("predicted_ms") or 0)) / 1000, 2)}
        rows.append(row)
        log("speed %s #%d: prompt %s tok in %.2fs, %s tok at %.1f tok/s" % (
            name, rep, row["prompt_n"], row["ttft_s"], row["predicted_n"], row["predicted_per_s"] or 0))
        return r["message"]

    system = {"role": "system", "content": suite.system}
    history = json.loads(suite.fixture(sp["long_history"]))
    call = {"id": "call_speed", "type": "function", "function": {"name": "web_search", "arguments": json.dumps(
        {"query": "Austin FC match result last night", "objective": "Final score and key facts of Austin FC's latest match"})}}
    for rep in range(sp["repeats"]):
        m1 = [system, {"role": "user", "content": sp["cold_prompt"]}]
        reply = measure("cold", rep, m1, cache=False)
        server.complete(suite.prepare(m1), suite.tools, seed=1, max_tokens=1, cache=True)  # prime the cache
        m2 = m1 + [{"role": "assistant", "content": reply.get("content") or ""}, {"role": "user", "content": sp["warm_followup"]}]
        measure("warm", rep, m2, cache=True)
        m3 = [system, {"role": "user", "content": sp["search_question"]}]
        server.complete(suite.prepare(m3), suite.tools, seed=1, max_tokens=1, cache=True)  # the request that made the tool call
        m3 += [{"role": "assistant", "content": "", "tool_calls": [call]},
               {"role": "tool", "tool_call_id": "call_speed", "name": "web_search", "content": suite.fixture(sp["search_fixture"])}]
        measure("after_search", rep, m3, cache=True)
        m4 = [system] + history + [{"role": "user", "content": sp["long_followup"]}]
        reply = measure("long_cold", rep, m4, cache=False)
        server.complete(suite.prepare(m4), suite.tools, seed=1, max_tokens=1, cache=True)
        m5 = m4 + [{"role": "assistant", "content": reply.get("content") or ""}, {"role": "user", "content": "ok thanks, and one tip for tomorrow?"}]
        measure("long_warm", rep, m5, cache=True)
    (run_dir / "speed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    summary = {}
    for name in sorted({r["scenario"] for r in rows}):
        rs = [r for r in rows if r["scenario"] == name]
        summary[name] = {k: statistics.median([r[k] for r in rs if r[k] is not None])
                         for k in ("prompt_n", "ttft_s", "total_s", "prompt_per_s", "predicted_per_s")}
    return summary


def memory_summary(run_dir):
    f = run_dir / "memory.csv"
    rows = [l.split(",") for l in f.read_text().splitlines()[1:]] if f.exists() else []
    rows = [[int(x) for x in r] for r in rows if len(r) == 5 and all(x.lstrip("-").isdigit() for x in r)]
    if not rows:
        return {}
    # MLX's own peak (weights, KV cache, activations) from the timings of every request; RSS may not count Metal buffers.
    peaks = []
    for name in ("cases.jsonl", "speed.jsonl"):
        f = run_dir / name
        for r in map(json.loads, f.read_text().splitlines() if f.exists() else []):
            peaks += [(st.get("timings") or {}).get("peak_memory") for st in r.get("stats", [])] + [r.get("peak_memory_gb")]
    peaks = [p for p in peaks if p]
    return {"peak_rss_mb": max(r[1] for r in rows), "mlx_peak_mb": round(max(peaks) * 1000) if peaks else None,
            "min_free_pct": min(r[2] for r in rows),
            "swap_growth_mb": max(r[3] for r in rows) - rows[0][3], "max_pressure_level": max(r[4] for r in rows),
            "samples": len(rows)}


def on_sigterm(signum, frame):
    raise SystemExit("stopped by SIGTERM")


def write_status(run_dir, **kw):
    f = run_dir / "status.json"
    status = json.loads(f.read_text()) if f.exists() else {}
    status.update(kw, updated=time.strftime("%Y-%m-%dT%H:%M:%S"))
    f.write_text(json.dumps(status, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--suite", default="v2")
    ap.add_argument("--run-dir")
    ap.add_argument("--only", default="")
    ap.add_argument("--samples", type=int, default=RUNTIME["samples"])
    ap.add_argument("--skip-speed", action="store_true")
    a = ap.parse_args()
    cfg = json.loads((ROOT / a.config).read_text())
    suite = Suite(a.suite)
    run_dir = pathlib.Path(a.run_dir) if a.run_dir else RESULTS / cfg["id"] / time.strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    lock = open(RESULTS / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another collect run holds the lock")
    # Detached runs ignore SIGINT; `run.sh stop` sends SIGTERM, which must still reach the cleanup below.
    signal.signal(signal.SIGTERM, on_sigterm)
    log("run dir %s" % run_dir)
    write_status(run_dir, state="preflight", config=cfg["id"], pid=os.getpid())
    server = Server(cfg, run_dir)
    try:
        kill_strays()
        model = model_dir(cfg)
        base_free = wait_for_memory(MEM["min_free_pct_to_start"], MEM["recover_timeout_s"])
        meta = {"config": cfg, "runtime": RUNTIME, "suite": a.suite, "samples": a.samples, "only": a.only,
                "start_free_pct": base_free, "start_swap_mb": swap_mb(),
                "mac": sh("sysctl -n machdep.cpu.brand_string hw.memsize; sw_vers -productVersion").split("\n"),
                "server_version": sh("%s -c 'import mlx_vlm, mlx.core; print(\"mlx-vlm\", mlx_vlm.__version__, \"mlx\", mlx.core.__version__)'"
                                     % path(RUNTIME["python"]))}
        server.start(model)
        meta["server"] = server.health()
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=1))
        write_status(run_dir, state="cases")
        run_cases(suite, server, run_dir, a.samples, set(filter(None, a.only.split(","))))
        if not a.skip_speed:
            write_status(run_dir, state="speed")
            write_status(run_dir, speed=run_speed(suite, server, run_dir))
        write_status(run_dir, state="done")
    except BaseException as e:
        write_status(run_dir, state="failed", error=str(e))
        log("FAILED: %s" % e)
        raise
    finally:
        server.stop()
        write_status(run_dir, memory=memory_summary(run_dir))
        log("server stopped; waiting for memory to recover")
        try:
            wait_for_memory(MEM["min_free_pct_to_start"], MEM["recover_timeout_s"])
        except SystemExit as e:
            log(str(e))
        log("cooldown %ds" % RUNTIME["cooldown_s"])
        time.sleep(RUNTIME["cooldown_s"])
        log("finished")


if __name__ == "__main__":
    sys.exit(main())
