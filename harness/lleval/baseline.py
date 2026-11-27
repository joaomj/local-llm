"""Generate the frozen baseline answers that every local model is judged against.

Runs once per suite version, through OpenRouter with zero data retention. Resumes if stopped;
never rewrites finished rows. Needs OPENROUTER_API_KEY.

    python3 -m lleval.baseline [--suite v1]
"""
import argparse
import concurrent.futures as cf
import json
import os
import threading

from lleval.common import Suite, check_case, post_json, run_case

MODEL = "deepseek/deepseek-v4.1-flash-1017"
SAMPLES = 3


def complete(messages, tools, seed, tools_off):
    body = {"model": MODEL, "messages": messages, "tools": tools, "tool_choice": "none" if tools_off else "auto",
            "max_tokens": 1024, "seed": seed,
            "reasoning": {"enabled": False}, "provider": {"zdr": True, "data_collection": "deny"}, "usage": {"include": True}}
    d = post_json("https://openrouter.ai/api/v1/chat/completions", body,
                  {"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]})
    if "choices" not in d:
        raise RuntimeError(json.dumps(d)[:500])
    return {"message": d["choices"][0]["message"], "usage": d.get("usage")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="v1")
    a = ap.parse_args()
    suite = Suite(a.suite)
    out = suite.dir / "baseline.jsonl"
    done = {(r["case"], r["sample"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    todo = [(c, s) for s in range(SAMPLES) for c in suite.cases if (c["id"], s) not in done]
    lock = threading.Lock()

    def one(job):
        case, sample = job
        transcript, stats = run_case(suite, case, lambda m, off: complete(m, suite.tools, 1000 + sample, off))
        row = {"case": case["id"], "group": case["group"], "sample": sample, "model": MODEL,
               "checks": check_case(case, transcript), "transcript": transcript, "stats": stats}
        with lock, open(out, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        return case["id"], sample, sum((s["usage"] or {}).get("cost") or 0 for s in stats)

    cost = 0.0
    with cf.ThreadPoolExecutor(8) as ex:
        for cid, sample, c in ex.map(one, todo):
            cost += c
            print("baseline %s sample %d done" % (cid, sample), flush=True)
    print("baseline: %d new rows, cost $%.4f" % (len(todo), cost))


if __name__ == "__main__":
    main()
