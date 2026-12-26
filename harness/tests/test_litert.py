"""collect.py against a fake litert-lm serve: streaming chat completions, client-side
timings from SSE + usage, cold reset requests, and speed runs without MLX cache priming.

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

CFG = json.loads((collect.ROOT / "configs" / "gemma-4-e2b-it-coreai.json").read_text())


class FakeLitert(http.server.BaseHTTPRequestHandler):
    log = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or "{}")
        FakeLitert.log.append(body)
        if not body.get("stream"):
            data = json.dumps({"choices": [{"message": {"role": "assistant", "content": "ok"},
                                            "finish_reason": "stop"}], "usage": {}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        want_call = any("call" in (m.get("content") or "") for m in body.get("messages", []) if m.get("role") == "user")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        chunks = [{"choices": [{"delta": {"role": "assistant"}, "finish_reason": None}]}]
        if want_call:
            chunks.append({"choices": [{"delta": {"tool_calls": [{
                "index": 0, "id": "call_x", "type": "function",
                "function": {"name": "memory_search_items", "arguments": "{\"query\": \"dog\"}"}}]},
                "finish_reason": None}]})
            chunks.append({"choices": [{"delta": {}, "finish_reason": "tool_calls"}]})
            chunks.append({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 1,
                                                    "prompt_tokens_details": {"cached_tokens": 0}}})
        else:
            chunks += [
                {"choices": [{"delta": {"content": "Hi"}, "finish_reason": None}]},
                {"choices": [{"delta": {"content": " there"}, "finish_reason": None}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
                {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 2,
                                          "prompt_tokens_details": {"cached_tokens": 0}}},
            ]
        for c in chunks:
            self.wfile.write(b"data: " + json.dumps(c).encode() + b"\n\n")
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def log_message(self, *args):
        pass


class Alive:
    def poll(self):
        return None


class Litert(unittest.TestCase):
    def setUp(self):
        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), FakeLitert)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.run_dir = pathlib.Path(tempfile.mkdtemp())
        self.server = collect.Server(CFG, self.run_dir)
        self.server.url = "http://127.0.0.1:%d" % self.httpd.server_port
        self.server.model, self.server.proc = "/models/gemma.litertlm", Alive()
        FakeLitert.log = []
        collect.log = lambda msg: None

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def test_config_is_litert_backend(self):
        self.assertEqual(collect.backend_of(CFG), "litert")

    def test_missing_file_refuses_with_queue_hint(self):
        with self.assertRaises(SystemExit) as e:
            collect.model_path(CFG)
        self.assertIn("queue.sh", str(e.exception))

    def test_stream_request_body_and_timings(self):
        out = self.server.complete([{"role": "user", "content": "hi"}],
                                   [{"type": "function", "function": {"name": "memory_search_items"}}],
                                   seed=7, max_tokens=32, tools_off=True)
        (body,) = FakeLitert.log
        self.assertTrue(body["stream"])
        self.assertEqual(body["stream_options"], {"include_usage": True})
        self.assertEqual(body["model"], "/models/gemma.litertlm")
        self.assertEqual(body["seed"], 7)
        self.assertEqual(body["max_tokens"], 32)
        self.assertEqual((body["temperature"], body["top_p"], body["top_k"]), (1.0, 0.95, 64))
        self.assertEqual(body["tool_choice"], "none")
        self.assertNotIn("chat_template_kwargs", body)
        self.assertEqual(out["message"]["content"], "Hi there")
        self.assertEqual(out["timings"]["prompt_n"], 10)
        self.assertEqual(out["timings"]["predicted_n"], 2)
        self.assertGreater(out["timings"]["predicted_per_second"], 0)
        self.assertEqual(out["finish_reason"], "stop")

    def test_tool_call_stream_parses_openai_shape(self):
        out = self.server.complete([{"role": "user", "content": "call"}], [{"type": "function"}])
        (call,) = out["message"]["tool_calls"]
        self.assertEqual(call["id"], "call_x")
        self.assertEqual(call["function"]["name"], "memory_search_items")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"query": "dog"})
        self.assertEqual(out["finish_reason"], "tool_calls")

    def test_cold_call_resets_conversation_cache_then_streams(self):
        self.server.complete([{"role": "user", "content": "hi"}], cache=False)
        reset, stream = FakeLitert.log
        self.assertFalse(reset.get("stream", False))
        self.assertEqual(reset["messages"], [{"role": "user", "content": "reset"}])
        self.assertEqual(reset["max_tokens"], 1)
        self.assertEqual(reset["seed"], 1)
        self.assertTrue(stream["stream"])

    def test_speed_skips_mlx_primes(self):
        suite = Suite("v4")
        suite.speed = dict(suite.speed, repeats=1)
        summary = collect.run_speed(suite, self.server, self.run_dir)
        # cold(reset+stream), warm, after_search, long_cold(reset+stream), long_warm
        self.assertEqual(len(FakeLitert.log), 7)
        self.assertEqual(sum(not b.get("stream", False) for b in FakeLitert.log), 2)
        self.assertEqual(summary["warm"]["predicted_per_s"] > 0, True)


if __name__ == "__main__":
    unittest.main()
