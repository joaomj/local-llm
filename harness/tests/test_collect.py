"""collect.py against a fake mlx-vlm server: what each request carries, a cold measurement starts from an empty
prefix cache, and the speed and memory numbers come from the server's timings.

    cd harness && python3 -m unittest discover -s tests
"""
import http.server
import json
import pathlib
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from lleval import collect  # noqa: E402
from lleval.common import Suite  # noqa: E402

CFG = json.loads((collect.ROOT / "configs" / "lfm3-1.7b-mlx-8bit.json").read_text())


class FakeMLX(http.server.BaseHTTPRequestHandler):
    log = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or "{}")
        FakeMLX.log.append((self.path, body))
        if self.path == "/v1/cache/reset":
            out = {"enabled": True, "status": "cleared"}
        elif body.get("messages", [{}])[-1].get("content") == "malformed":
            # mlx-vlm 0.8.4 answers 500 with this body when no tool call parses (tools/types.py).
            data = json.dumps({"error": {"type": "server_error", "code": "tool_call_parse_error",
                                         "message": "The model generated tool calls, but none could be parsed."}}).encode()
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        else:
            # Fields as mlx-vlm 0.8.4 returns them (GenerationTimings in server/schemas.py).
            out = {"choices": [{"message": {"role": "assistant", "content": "Monstera Mash."}, "finish_reason": "stop"}],
                   "timings": {"prompt_n": 1300, "cache_n": 0, "prompt_ms": 1300.0, "prompt_per_second": 1000.0,
                               "predicted_n": 20, "predicted_ms": 400.0, "predicted_per_second": 50.0, "peak_memory": 2.1}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Alive:
    def poll(self):
        return None


class Collect(unittest.TestCase):
    def setUp(self):
        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), FakeMLX)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.run_dir = pathlib.Path(tempfile.mkdtemp())
        self.server = collect.Server(CFG, self.run_dir)
        self.server.url = "http://127.0.0.1:%d" % self.httpd.server_port
        self.server.model, self.server.proc = "/snapshots/lfm3", Alive()
        FakeMLX.log = []
        collect.log = lambda msg: None

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def test_request_carries_model_sampling_and_thinking(self):
        self.server.complete([{"role": "user", "content": "hi"}], [{"type": "function"}], tools_off=True)
        (route, body), = FakeMLX.log
        self.assertEqual(route, "/v1/chat/completions")
        self.assertEqual(body["model"], "/snapshots/lfm3")
        self.assertEqual((body["repetition_penalty"], body["top_k"], body["temperature"]), (1.1, 50, 0.1))
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(body["tool_choice"], "none")
        self.assertNotIn("cache_prompt", body)

    def test_tool_turn_space_only_touches_textless_call_turns_without_reasoning(self):
        call = {"id": "c1", "type": "function", "function": {"name": "search_web", "arguments": "{}"}}
        msgs = [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "", "tool_calls": [call]},
            {"role": "assistant", "content": "", "reasoning_content": "thinking", "tool_calls": [call]},
            {"role": "assistant", "content": "text", "tool_calls": [call]},
            {"role": "assistant", "content": ""},
        ]
        out = collect.tool_turn_space(msgs)
        self.assertEqual([m.get("content") for m in out], ["hi", " ", "", "text", ""])
        self.assertEqual(msgs[1]["content"], "")  # input not mutated

    def test_tool_turn_space_flag_rewrites_messages_on_the_wire(self):
        self.server.cfg = dict(CFG, tool_turn_space=True)
        call = {"id": "c1", "type": "function", "function": {"name": "search_web", "arguments": "{}"}}
        self.server.complete([{"role": "assistant", "content": "", "tool_calls": [call]}], [{"type": "function"}])
        (_, body), = FakeMLX.log
        self.assertEqual(body["messages"][0]["content"], " ")

    def test_speed_resets_the_cache_before_each_cold_measurement(self):
        suite = Suite("v4")
        suite.speed = dict(suite.speed, repeats=1)
        summary = collect.run_speed(suite, self.server, self.run_dir)
        routes = [r for r, _ in FakeMLX.log]
        # cold, prime, warm, prime, after_search, long_cold, prime, long_warm
        self.assertEqual(routes.count("/v1/cache/reset"), 2)
        self.assertEqual(routes[0], "/v1/cache/reset")
        long_cold = next(i for i, (r, b) in enumerate(FakeMLX.log) if r.endswith("completions") and len(b["messages"]) > 100)
        self.assertEqual(routes[long_cold - 1], "/v1/cache/reset")
        self.assertEqual(summary["warm"]["ttft_s"], 1.3)
        self.assertEqual(summary["warm"]["predicted_per_s"], 50.0)

    def test_memory_summary_reports_the_mlx_peak(self):
        collect.run_speed(Suite("v4"), self.server, self.run_dir)
        (self.run_dir / "memory.csv").write_text("epoch,rss_mb,available_pct,swap_used_mb,pressure_level\n1,900,70,300,1\n2,950,68,300,1\n")
        m = collect.memory_summary(self.run_dir)
        self.assertEqual((m["peak_rss_mb"], m["mlx_peak_mb"], m["swap_growth_mb"]), (950, 2100, 0))

    def test_malformed_tool_call_does_not_abort_the_run(self):
        out = self.server.complete([{"role": "user", "content": "malformed"}], [{"type": "function"}])
        self.assertIn("none could be parsed", out["message"]["malformed_tool_call"])

    def test_other_server_errors_stop_the_run(self):
        self.httpd.RequestHandlerClass = type("Broken", (FakeMLX,), {"do_POST": lambda self: (self.send_error(500, "boom"))})
        with self.assertRaises(SystemExit):
            self.server.complete([{"role": "user", "content": "anything"}], [])

    def test_config_without_either_backend_is_refused(self):
        with self.assertRaises(SystemExit) as e:
            collect.model_path({"id": "no-backend"})
        self.assertIn("neither", str(e.exception))

    def test_gguf_config_is_llama_backend_and_resolves_its_file(self):
        cfg = json.loads((collect.ROOT / "configs" / "muse-glimmer-15-30b-uncensored-iq2_xxs.json").read_text())
        self.assertEqual(collect.backend_of(cfg), "llama")
        # Not downloaded here; resolution must refuse with the queue hint, not crash.
        with self.assertRaises(SystemExit) as e:
            collect.model_path(cfg)
        self.assertIn("queue.sh", str(e.exception))

    def test_available_pct_uses_systemwide_free_percentage(self):
        out = ("The system has 17179869184 (1048576 pages with a page size of 16384).\n\n"
               "Pages free: 126530 \nPages inactive: 343089 \n"
               "System-wide memory free percentage: 81%\n")
        self.assertEqual(collect.parse_available_pct(out), 81)
        with self.assertRaises(ValueError):
            collect.parse_available_pct("Pages free: 126530\n")

    def test_llama_request_uses_alias_and_cache_prompt_not_reset(self):
        cfg = json.loads((collect.ROOT / "configs" / "muse-glimmer-15-30b-uncensored-iq2_xxs.json").read_text())
        server = collect.Server(cfg, self.run_dir)
        server.url = self.server.url
        server.model, server.proc = "/models/muse.gguf", Alive()
        server.complete([{"role": "user", "content": "hi"}], [], cache=False)
        server.complete([{"role": "user", "content": "hi"}], [], cache=True)
        routes = [r for r, _ in FakeMLX.log]
        self.assertNotIn("/v1/cache/reset", routes)
        cold, warm = [b for _, b in FakeMLX.log]
        self.assertEqual(cold["model"], cfg["id"])
        self.assertIs(cold["cache_prompt"], False)
        self.assertNotIn("cache_prompt", warm)


if __name__ == "__main__":
    unittest.main()
