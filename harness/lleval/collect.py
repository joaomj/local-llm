"""Run the suite and the speed scenarios against one model on the Mac mini.

The backend follows the config: an "mlx" section is served by mlx-vlm, a "gguf" section by
llama-server (--jinja). Same suite, same checks, same recordings either way; only the server
process, its readiness probe, and its cold-cache trick differ.

Runs on the Mac, detached (see run.sh). One run at a time (lock file). Rerunning with
--run-dir resumes: finished (case, sample) pairs are skipped.

    python3 -m lleval.collect --config configs/<id>.json [--suite v4] [--run-dir DIR] [--only W01-weather,...] [--samples N] [--skip-speed] [--vibes]
"""
import argparse
import fcntl
import json
import os
import pathlib
import re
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
# Plain ssh PATH misses the Homebrew tools in ~/homebrew/bin (uv, hf, llama-server, tmux live there;
# only login shells get it). Put it first so subprocesses find the same tools everywhere.
os.environ["PATH"] = str(HOME / "homebrew" / "bin") + os.pathsep + os.environ.get("PATH", "")


def path(p):
    return pathlib.Path(os.path.expanduser(p))


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


# Available memory: the "System-wide memory free percentage" memory_pressure itself reports
# (system accounting). The old (free + inactive)/total formula understated it (45% vs the
# system's 81% on an idle mini, 2026-12-26: active file-cache pages from earlier model reads
# are instantly reclaimable but counted against it), failing the start gate on an idle machine.
# Used for the start gate and sampled for the report. It no longer aborts a run
# (abort_available_pct is 0): under a big mmap'd model the free percentage collapses while swap
# stays at zero (Qwen3.6 aborts, 2026-12-19), so pressure level and swap growth are the watchdog's
# real backstops. Same parse in mac/watchdog.sh; keep in step.
def parse_available_pct(memory_pressure_output):
    m = re.search(r"System-wide memory free percentage:\s*(\d+)%", memory_pressure_output)
    if not m:
        raise ValueError("no System-wide memory free percentage in memory_pressure output")
    return int(m.group(1))


def available_pct():
    return parse_available_pct(sh("memory_pressure"))


def swap_mb():
    return int(sh("sysctl -n vm.swapusage | awk '{for (i=1;i<=NF;i++) if ($i==\"used\") {v=$(i+2); sub(\"M\",\"\",v); printf \"%d\", v}}'"))


def pressure():
    return int(sh("sysctl -n kern.memorystatus_vm_pressure_level"))


STRAY = "pgrep -f 'llm-eval/mlx-vlm-.*mlx_vlm.server'"
LLAMA_STRAY = "pgrep -f 'llama-server.*--port %d'" % RUNTIME["port"]


def kill_strays():
    """Stop any server this harness started earlier (the pinned mlx-vlm venv, or llama-server on our port)."""
    for pattern in (STRAY, LLAMA_STRAY):
        pids = sh(pattern).split()
        for pid in pids:
            log("stopping leftover server %s" % pid)
            sh("kill %s" % pid)
        deadline = time.time() + 20
        while pids and time.time() < deadline and sh(pattern):
            time.sleep(1)
        for pid in sh(pattern).split():
            sh("kill -9 %s" % pid)


def wait_for_memory(min_available, timeout):
    deadline = time.time() + timeout
    while True:
        avail, level = available_pct(), pressure()
        if avail >= min_available and level == 1:
            return avail
        if time.time() > deadline:
            raise SystemExit("memory not available: available %d%% (need %d%%), pressure level %d" % (avail, min_available, level))
        log("waiting for memory: available %d%%, pressure %d" % (avail, level))
        time.sleep(10)


def backend_of(cfg):
    if cfg.get("mlx"):
        return "mlx"
    if cfg.get("gguf"):
        return "llama"
    if cfg.get("litert"):
        return "litert"
    raise SystemExit("config %s has neither an \"mlx\" nor a \"gguf\" nor a \"litert\" section" % cfg["id"])


def model_path(cfg):
    """Where the downloaded weights live: the pinned MLX snapshot, or the GGUF/litertlm file queue.sh fetched."""
    if backend_of(cfg) == "mlx":
        repo, rev = cfg["mlx"]["repo"], cfg["mlx"]["revision"]
        out = subprocess.run([str(path(RUNTIME["python"])), "-c",
                              "import sys; from huggingface_hub import snapshot_download; "
                              "print(snapshot_download(sys.argv[1], revision=sys.argv[2], local_files_only=True))", repo, rev],
                             capture_output=True, text=True)
        if out.returncode:
            raise SystemExit("model %s@%s is not downloaded; run mac/queue.sh %s: %s" % (repo, rev, cfg["id"], out.stderr.strip()[-300:]))
        return out.stdout.strip()
    section = cfg.get("gguf") or cfg["litert"]
    p = path(RUNTIME.get("gguf_dir", "~/llm-eval/models")) / section["file"]
    if not p.is_file():
        raise SystemExit("model file %s is not downloaded; run mac/queue.sh %s" % (p, cfg["id"]))
    return str(p)


model_dir = model_path


def tool_turn_space(messages):
    """One-space content for past assistant tool-call turns with no text or reasoning (llama.cpp#34360).

    LFM3's template renders such a turn as `<think></think><tool_call>`, identical to the
    thinking-off generation prompt, so the model calls another tool instead of replying.
    A single space renders `<think></think> <tool_call>`, which breaks the collision;
    measured upstream at 12/12 loops -> 0/12, with correct next-step calls unchanged 12/12.
    Turns carrying reasoning_content are left alone: their rendered think block already
    differs from the generation prompt.
    """
    out = []
    for m in messages:
        if (m.get("role") == "assistant" and m.get("tool_calls")
                and not (m.get("content") or "").strip() and not m.get("reasoning_content")):
            m = dict(m, content=" ")
        out.append(m)
    return out


class Server:
    def __init__(self, cfg, run_dir):
        self.cfg, self.run_dir = cfg, run_dir
        self.backend = backend_of(cfg)
        self.url = "http://127.0.0.1:%d" % RUNTIME["port"]
        self.abort_file = run_dir / "ABORT"

    def start(self, model):
        if self.abort_file.exists():
            self.abort_file.unlink()
        self.model = model
        if self.backend == "mlx":
            cmd = [str(path(RUNTIME["python"])), "-m", "mlx_vlm.server", "--host", "127.0.0.1", "--port", str(RUNTIME["port"]),
                   "--model", model] + RUNTIME["server_args"] + self.cfg.get("server_args", [])
            env = dict(os.environ, **RUNTIME["server_env"])
        elif self.backend == "litert":
            lt = self.cfg["litert"]
            config = self.run_dir / "litert-lm-config.json"
            default = {"backend": lt.get("backend", "npu"),
                       "max_num_tokens": lt.get("max_num_tokens", self.cfg.get("ctx_size", 32768)),
                       "speculative_decoding": lt.get("speculative_decoding", "off"),
                       "thinking": bool(lt.get("thinking", False))}
            if lt.get("cache"):
                default["cache"] = lt["cache"]
            config.write_text(json.dumps({"default": default}, indent=1) + "\n")
            bin_ = str(path(RUNTIME.get("litert_lm", {}).get("bin", "litert-lm")))
            cmd = [bin_, "serve", "--host", "127.0.0.1", "--port", str(RUNTIME["port"]), "--config", str(config)] + lt.get("server_args", [])
            env = dict(os.environ)
        else:
            ll = RUNTIME.get("llama_server", {})
            # A config with a "draft" section (speculative drafting) names its file with {draft_path} in server_args.
            draft_path = str(path(RUNTIME.get("gguf_dir", "~/llm-eval/models")) / self.cfg["draft"]["file"]) if self.cfg.get("draft") else None
            extra = [draft_path if a == "{draft_path}" else a for a in self.cfg.get("server_args", [])]
            cmd = [ll.get("bin", "llama-server"), "--model", model, "--alias", self.cfg["id"],
                   "--host", "127.0.0.1", "--port", str(RUNTIME["port"]),
                   "--ctx-size", str(self.cfg.get("ctx_size", 32768))] + ll.get("args", []) + extra
            env = dict(os.environ)
        log("starting: " + " ".join(cmd))
        self.proc = subprocess.Popen(cmd, stdout=open(self.run_dir / "server.log", "a"), stderr=subprocess.STDOUT, env=env)
        self.watchdog = subprocess.Popen(
            ["sh", str(ROOT / "mac" / "watchdog.sh"), str(self.proc.pid), str(self.run_dir / "memory.csv"),
             str(self.abort_file), str(swap_mb()), str(MEM["abort_available_pct"]), str(self.cfg.get("abort_swap_growth_mb", MEM["abort_swap_growth_mb"])),
             str(self.cfg.get("abort_pressure_level", MEM["abort_pressure_level"]))])
        deadline = time.time() + RUNTIME["load_timeout_s"]
        while time.time() < deadline:
            self.check_alive()
            if self.backend == "mlx":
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
            elif self.backend == "litert":
                if self.litert_ready():
                    t0 = time.perf_counter()
                    try:
                        post_json(self.url + "/v1/chat/completions",
                                  {"model": model, "messages": [{"role": "user", "content": "hi"}],
                                   "max_tokens": 1, "temperature": 0},
                                  timeout=max(1, deadline - time.time()))
                    except urllib.error.HTTPError as e:
                        self.check_alive()
                        raise SystemExit("litert-lm could not load the model: %s" % e.read().decode("utf-8", "replace")[:300])
                    except (urllib.error.URLError, OSError) as e:
                        self.check_alive()
                        raise SystemExit("litert-lm did not finish loading the model in %ds: %s" % (RUNTIME["load_timeout_s"], e))
                    self.load_secs = round(time.perf_counter() - t0, 1)
                    log("litert-lm loaded model in %.1fs" % self.load_secs)
                    return
            elif self.llama_ready():
                # llama-server parses tool calls itself (--jinja); /v1/models listing our alias is the ready signal.
                # A template without tools surfaces later as text answers, which the checks record as failures.
                return
            time.sleep(2)
        raise SystemExit("server did not load the model in %ds" % RUNTIME["load_timeout_s"])

    def litert_ready(self):
        try:
            with urllib.request.urlopen(self.url + "/v1/models", timeout=5) as r:
                return r.status == 200
        except (urllib.error.URLError, OSError, ValueError):
            return False

    def llama_ready(self):
        try:
            with urllib.request.urlopen(self.url + "/v1/models", timeout=5) as r:
                models = json.load(r)
        except (urllib.error.URLError, OSError, ValueError):
            return False
        return any(m.get("id") == self.cfg["id"] for m in models.get("data", []))

    def check_alive(self):
        if self.abort_file.exists():
            raise SystemExit("watchdog stopped the server: " + self.abort_file.read_text().strip())
        if self.proc.poll() is not None:
            raise SystemExit("server (%s) exited with code %s; see server.log" % (self.backend, self.proc.returncode))

    def health(self):
        with urllib.request.urlopen(self.url + "/health", timeout=5) as r:
            return json.load(r)

    def complete(self, messages, tools=None, seed=1, max_tokens=None, cache=True, tools_off=False):
        self.check_alive()
        if self.backend == "litert":
            return self._complete_litert(messages, tools=tools, seed=seed, max_tokens=max_tokens, cache=cache, tools_off=tools_off)
        # Cold means an empty prefix cache. mlx-vlm has no per-request switch, so reset it;
        # llama-server takes cache_prompt=false on the request itself.
        if not cache and self.backend == "mlx":
            post_json(self.url + "/v1/cache/reset", {}, timeout=30)
        if self.cfg.get("tool_turn_space"):
            messages = tool_turn_space(messages)
        body = dict(self.cfg["sampling"], messages=messages, seed=seed,
                    max_tokens=max_tokens or self.cfg.get("max_tokens", RUNTIME["max_tokens"]))
        # mlx-vlm names the loaded snapshot path; llama-server names the alias it was started with.
        # Another name would make mlx-vlm load that model instead.
        body["model"] = self.model if self.backend == "mlx" else self.cfg["id"]
        if not cache and self.backend == "llama":
            body["cache_prompt"] = False
        if self.cfg.get("chat_template_kwargs"):
            body["chat_template_kwargs"] = self.cfg["chat_template_kwargs"]
        if tools:
            body["tools"] = tools
            if tools_off:
                body["tool_choice"] = "none"
        try:
            d = post_json(self.url + "/v1/chat/completions", body, timeout=self.cfg.get("request_timeout_s", RUNTIME["request_timeout_s"]))
        except urllib.error.HTTPError as e:
            self.check_alive()
            raw = e.read().decode("utf-8", "replace")
            try:
                err = json.loads(raw).get("error") or {}
            except ValueError:
                err = {}
            msg = err.get("message") or ""
            if e.code == 500 and (err.get("code") == "tool_call_parse_error" or "peg-native" in msg):
                # A model turn the server cannot parse as a tool call (mlx-vlm parse error, or
                # llama.cpp rejecting a model's native format such as Muse Glimmer's `to=tool<|message|>`);
                # the case records the failure and the run continues.
                log("malformed tool call from the model: %s" % msg)
                return {"message": {"content": "", "malformed_tool_call": msg or "unparseable tool call"},
                        "finish_reason": "tool_calls", "timings": None, "usage": None}
            raise SystemExit("server HTTP %d: %s" % (e.code, (err.get("message") or raw)[:300]))
        except (urllib.error.URLError, OSError):
            self.check_alive()
            raise
        return {"message": d["choices"][0]["message"], "finish_reason": d["choices"][0].get("finish_reason"),
                "timings": d.get("timings"), "usage": d.get("usage")}

    def _complete_litert(self, messages, tools=None, seed=1, max_tokens=None, cache=True, tools_off=False):
        """Chat completion through litert-lm serve. The server reports token counts but no
        timings, so the request is streamed and timings come from wall clock + the final usage
        chunk (time to first delta = prefill; the rest = decode). Conversation caching is
        keyed on the exact message history and sampler, so cold calls invalidate it with a
        one-token reset request before the measured request, and run_speed skips the MLX
        prefix-cache priming requests for this backend."""
        if not cache:
            reset = dict(self.cfg["sampling"], model=self.model,
                         messages=[{"role": "user", "content": "reset"}], seed=seed, max_tokens=1, temperature=0)
            try:
                post_json(self.url + "/v1/chat/completions", reset, timeout=self.cfg.get("request_timeout_s", RUNTIME["request_timeout_s"]))
            except urllib.error.HTTPError as e:
                self.check_alive()
                raise SystemExit("litert-lm reset request failed: %s" % e.read().decode("utf-8", "replace")[:300])
            except (urllib.error.URLError, OSError):
                self.check_alive()
                raise
        body = {k: v for k, v in self.cfg["sampling"].items() if k in ("temperature", "top_p", "top_k")}
        body.update(model=self.model, messages=messages, seed=seed,
                    max_tokens=max_tokens or self.cfg.get("max_tokens", RUNTIME["max_tokens"]),
                    stream=True, stream_options={"include_usage": True})
        if tools:
            body["tools"] = tools
            if tools_off:
                body["tool_choice"] = "none"
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        first = None
        text_parts, tool_calls, usage, finish_reason = [], {}, None, None
        try:
            with urllib.request.urlopen(req, timeout=self.cfg.get("request_timeout_s", RUNTIME["request_timeout_s"])) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        continue
                    if chunk.get("error"):
                        raise SystemExit("litert-lm stream error: %s" % str(chunk["error"])[:300])
                    if chunk.get("usage"):
                        usage = chunk["usage"]
                    for choice in chunk.get("choices") or []:
                        if choice.get("finish_reason") is not None:
                            finish_reason = choice["finish_reason"]
                        delta = choice.get("delta") or {}
                        content = delta.get("content") or ""
                        if content:
                            text_parts.append(content)
                            first = first or time.perf_counter()
                        if delta.get("reasoning_content"):
                            first = first or time.perf_counter()
                        for tc in delta.get("tool_calls") or []:
                            idx = tc.get("index", len(tool_calls))
                            cur = tool_calls.setdefault(idx, {"id": tc.get("id") or "call_%d" % idx,
                                                             "type": tc.get("type") or "function",
                                                             "function": {"name": "", "arguments": ""}})
                            fn = tc.get("function") or {}
                            if fn.get("name"):
                                cur["function"]["name"] = fn["name"]
                            if fn.get("arguments"):
                                args = fn["arguments"]
                                cur["function"]["arguments"] = args if isinstance(args, str) else json.dumps(args)
                            first = first or time.perf_counter()
        except urllib.error.HTTPError as e:
            self.check_alive()
            raise SystemExit("litert-lm HTTP %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:300]))
        except (urllib.error.URLError, OSError):
            self.check_alive()
            raise
        end = time.perf_counter()
        first = first or end
        usage = usage or {}
        prompt_n = usage.get("prompt_tokens") or 0
        cached_n = (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        predicted_n = usage.get("completion_tokens") or 0
        prefill_s = max(first - t0, 1e-3)
        decode_s = max(end - first, 1e-3)
        timings = {"prompt_n": prompt_n, "cache_n": cached_n,
                   "prompt_ms": round(prefill_s * 1000, 1),
                   "prompt_per_second": round((prompt_n - cached_n) / prefill_s, 1) if prompt_n > cached_n else 0,
                   "predicted_n": predicted_n, "predicted_ms": round(decode_s * 1000, 1),
                   "predicted_per_second": round(predicted_n / decode_s, 1) if predicted_n else 0}
        message = {"role": "assistant", "content": "".join(text_parts)}
        if tool_calls:
            message["tool_calls"] = [tool_calls[i] for i in sorted(tool_calls)]
        return {"message": message, "finish_reason": finish_reason, "timings": timings, "usage": usage}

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


def _error_row(case, sample, group, exc, suite):
    transcript = [{"role": "user", "content": (case.get("turns") or [""])[0]},
                  {"role": "assistant", "content": "", "error": str(exc)[:300]}]
    return {"case": case["id"], "sample": sample, "group": group, "secs": 0, "error": str(exc)[:300],
            "checks": check_case(case, transcript, suite.tools), "transcript": transcript, "stats": []}


def run_cases(suite, server, run_dir, samples, only, max_steps=4, deadline_s=240):
    out = run_dir / "cases.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if not r.get("error"):  # failed samples retry on resume; finished ones are skipped
                done.add((r["case"], r["sample"]))
    cases = [c for c in suite.cases if not only or c["id"] in only]
    total = len(cases) * samples
    for sample in range(samples):
        for case in cases:
            if (case["id"], sample) in done:
                continue
            t0 = time.time()
            server.check_alive()
            try:
                transcript, stats = run_case(suite, case, lambda m, off: server.complete(m, suite.tools, seed=1000 + sample, tools_off=off),
                                             max_steps=max_steps, deadline_s=deadline_s)
                row = {"case": case["id"], "group": case["group"], "sample": sample, "secs": round(time.time() - t0, 1),
                       "checks": check_case(case, transcript, suite.tools), "transcript": transcript, "stats": stats}
            except SystemExit:
                raise
            except Exception as e:
                log("case %s sample %d: ERROR %s (continuing)" % (case["id"], sample, e))
                row = _error_row(case, sample, case.get("group", "?"), e, suite)
                row["secs"] = round(time.time() - t0, 1)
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
    # mlx-vlm's prefix cache needs a priming request after a cache reset; litert-lm keeps its
    # conversation cache from the measured request itself, and a max_tokens=1 prime would
    # replace the cached assistant turn with a one-token reply, forcing the warm call cold.
    prime = server.backend != "litert"
    for rep in range(sp["repeats"]):
        m1 = [system, {"role": "user", "content": sp["cold_prompt"]}]
        reply = measure("cold", rep, m1, cache=False)
        if prime:
            server.complete(suite.prepare(m1), suite.tools, seed=1, max_tokens=1, cache=True)  # prime the cache
        m2 = m1 + [{"role": "assistant", "content": reply.get("content") or ""}, {"role": "user", "content": sp["warm_followup"]}]
        measure("warm", rep, m2, cache=True)
        m3 = [system, {"role": "user", "content": sp["search_question"]}]
        if prime:
            server.complete(suite.prepare(m3), suite.tools, seed=1, max_tokens=1, cache=True)  # the request that made the tool call
        m3 += [{"role": "assistant", "content": "", "tool_calls": [call]},
               {"role": "tool", "tool_call_id": "call_speed", "name": "web_search", "content": suite.fixture(sp["search_fixture"])}]
        measure("after_search", rep, m3, cache=True)
        m4 = [system] + history + [{"role": "user", "content": sp["long_followup"]}]
        reply = measure("long_cold", rep, m4, cache=False)
        if prime:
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
    # The server's own peak (weights, KV cache, activations) from the timings of every request; RSS may not
    # count Metal buffers. mlx-vlm reports it as peak_memory; llama-server does not report one (None then).
    peaks = []
    for name in ("cases.jsonl", "speed.jsonl"):
        f = run_dir / name
        for r in map(json.loads, f.read_text().splitlines() if f.exists() else []):
            peaks += [(st.get("timings") or {}).get("peak_memory") for st in r.get("stats", [])] + [r.get("peak_memory_gb")]
    peaks = [p for p in peaks if p]
    peak_mb = round(max(peaks) * 1000) if peaks else None
    return {"peak_rss_mb": max(r[1] for r in rows), "server_peak_mb": peak_mb, "mlx_peak_mb": peak_mb,
            "min_available_pct": min(r[2] for r in rows),
            "swap_growth_mb": max(r[3] for r in rows) - rows[0][3], "max_pressure_level": max(r[4] for r in rows),
            "samples": len(rows)}


def run_vibes(suite, server, run_dir, samples, max_steps=4, deadline_s=240):
    """Record the vibes cases (suite/<v>/vibes.json) exactly like ordinary cases; judging is lleval.vibes."""
    out = run_dir / "vibes.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if not r.get("error"):
                done.add((r["case"], r["sample"]))
    for sample in range(samples):
        for case in suite.vibes:
            if (case["id"], sample) in done:
                continue
            t0 = time.time()
            server.check_alive()
            try:
                transcript, stats = run_case(suite, case, lambda m, off: server.complete(m, suite.tools, seed=2000 + sample, tools_off=off),
                                             max_steps=max_steps, deadline_s=deadline_s)
                row = {"case": case["id"], "sample": sample, "secs": round(time.time() - t0, 1), "transcript": transcript, "stats": stats}
            except SystemExit:
                raise
            except Exception as e:
                log("vibes %s sample %d: ERROR %s (continuing)" % (case["id"], sample, e))
                row = _error_row(case, sample, "V", e, suite)
                row.pop("checks", None)
                row["secs"] = round(time.time() - t0, 1)
            with open(out, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            log("vibes %s sample %d: %.1fs" % (case["id"], sample, row["secs"]))
    return out


def release_memory():
    """After every run: kill any harness server and wait until the Mac's memory has recovered.

    Only processes are touched. Model weights are never deleted here (or anywhere in the
    harness) — removing weights needs the user's explicit permission.
    Returns the state afterwards, for status.json.
    """
    kill_strays()
    cleaned = True
    try:
        avail = wait_for_memory(MEM["min_free_pct_to_start"], MEM["recover_timeout_s"])
    except SystemExit as e:
        log(str(e))
        cleaned, avail = False, available_pct()
    state = {"cleaned": cleaned, "available_pct": avail, "pressure_level": pressure(), "swap_mb": swap_mb()}
    log("memory released: %s" % state)
    return state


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
    ap.add_argument("--suite", default="v4", help="Finrod-shaped suite; the only suite kept (v1-v3 phased out 2026-12-26)")
    ap.add_argument("--system-file", default=None, help="suite dir prompt variant (e.g. system-a1.md) instead of system.md")
    ap.add_argument("--run-dir")
    ap.add_argument("--only", default="")
    ap.add_argument("--samples", type=int, default=RUNTIME["samples"])
    ap.add_argument("--skip-speed", action="store_true")
    ap.add_argument("--vibes", action="store_true", default=None, help="record vibes cases (default on when the suite has them)")
    ap.add_argument("--skip-vibes", action="store_true")
    ap.add_argument("--max-tool-steps", type=int, default=4, help="hard tool-round limit per turn (doomloop guard)")
    ap.add_argument("--case-timeout", type=int, default=240, help="hard seconds per turn (doomloop guard)")
    a = ap.parse_args()
    cfg = json.loads((ROOT / a.config).read_text())
    suite = Suite(a.suite, a.system_file)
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
        model = model_path(cfg)
        base_free = wait_for_memory(MEM["min_free_pct_to_start"], MEM["recover_timeout_s"])
        if server.backend == "mlx":
            version = sh("%s -c 'import mlx_vlm, mlx.core; print(\"mlx-vlm\", mlx_vlm.__version__, \"mlx\", mlx.core.__version__)'"
                         % path(RUNTIME["python"]))
        elif server.backend == "litert":
            version = sh("%s --version 2>&1 | head -1" % path(RUNTIME.get("litert_lm", {}).get("bin", "litert-lm")))
        else:
            version = sh("%s --version 2>&1 | head -1" % RUNTIME.get("llama_server", {}).get("bin", "llama-server"))
        meta = {"config": cfg, "backend": server.backend, "runtime": RUNTIME, "suite": a.suite, "system_file": suite.system_file, "samples": a.samples, "only": a.only,
                "start_available_pct": base_free, "start_swap_mb": swap_mb(),
                "mac": sh("sysctl -n machdep.cpu.brand_string hw.memsize; sw_vers -productVersion").split("\n"),
                "server_version": version}
        server.start(model)
        if server.backend == "mlx":
            meta["server"] = server.health()
        elif server.backend == "litert":
            meta["server"] = {"models": True, "load_secs": getattr(server, "load_secs", None)}
        else:
            meta["server"] = {"models": server.llama_ready()}
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=1))
        write_status(run_dir, state="cases")
        run_cases(suite, server, run_dir, a.samples, set(filter(None, a.only.split(","))),
                  max_steps=a.max_tool_steps, deadline_s=a.case_timeout)
        # Explicit --vibes wins over --skip-vibes, so callers can flip the default either way.
        if suite.vibes and (a.vibes if a.vibes is not None else not a.skip_vibes):
            write_status(run_dir, state="vibes")
            run_vibes(suite, server, run_dir, a.samples, max_steps=a.max_tool_steps, deadline_s=a.case_timeout)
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
        # Every run ends with the Mac's memory handed back, ready for the next run.
        # Failure to recover is recorded in status.json, not hidden and not fixed by deleting weights.
        write_status(run_dir, memory_after=release_memory())
        log("cooldown %ds" % RUNTIME["cooldown_s"])
        time.sleep(RUNTIME["cooldown_s"])
        log("finished")


if __name__ == "__main__":
    sys.exit(main())
