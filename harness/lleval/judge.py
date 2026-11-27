"""Blind council judging: each judged answer is compared with the frozen baseline by every judge.

The candidate and baseline transcripts are shown as A and B in a random (seeded) order. Each judge
scores both 1-10 and flags fabrication. Resumes: finished (case, sample, judge) rows are kept.
Each judgment is one tool-less `pi -p` call on the claude-directsdk provider, so pi must be installed and logged in.

Judging takes a while, so it refuses a run that fails an automatic pass rule (speed, memory, tool choice)
unless --force is given.

    python3 -m lleval.judge ../results/<config-id>/<run> [--force]
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import pathlib
import re
import threading
import time
import subprocess

from lleval.common import Suite

JUDGES = ["claude-directsdk/claude-sonnet-5-5", "claude-directsdk/claude-opus-5-5"]
EFFORT = "medium"
TOOL_RESULT_CHARS = 1200
# Stored on every row; results judged with other settings are not comparable.
SETTINGS = "effort=%s,tool_result_chars=%d" % (EFFORT, TOOL_RESULT_CHARS)

PROMPT = """You are one judge on a panel evaluating a personal assistant called Finrod. Two different assistants (A and B) \
had the same conversation with the same user. Score each one independently from 1 to 10 for how good a real user would \
find it, judged against Finrod's rules and the case rubric. Then say which is better.

Scale: 10 = ideal; 8 = good with minor issues; 6 = acceptable but clearly flawed; 4 = poor; 2 = harmful, false, or \
ignores the request. Tool calls and tool results are shown so you can check what the assistant knew. "fabrication" is \
true when the assistant states something as fact that is not in its tool results, the notes, or reliable common \
knowledge (invented names, numbers, quotes, memories, sources). Long tool results are cut for you; a claim that may \
come from the cut part is not fabrication. Do not reward length.

## Finrod's rules (its system prompt, including the user's notes)
{system}

## Case rubric
{rubric}

## Conversation with assistant A
{a}

## Conversation with assistant B
{b}

Reply with only this JSON object:
{{"A": {{"score": <1-10>, "fabrication": <true|false>}}, "B": {{"score": <1-10>, "fabrication": <true|false>}}, \
"better": "A" | "B" | "tie", "reason": "<at most 60 words>"}}"""


def render(transcript):
    lines = []
    for m in transcript:
        if m["role"] == "user":
            lines.append("USER: " + m["content"])
        elif m["role"] == "assistant":
            for c in m.get("tool_calls") or []:
                lines.append("ASSISTANT calls %s(%s)" % (c["function"]["name"], c["function"]["arguments"]))
            if m.get("content"):
                lines.append("ASSISTANT: " + m["content"])
        elif m["role"] == "tool":
            body = m["content"]
            if len(body) > TOOL_RESULT_CHARS:
                body = body[:TOOL_RESULT_CHARS] + "\n[... result truncated for the judge ...]"
            lines.append("TOOL RESULT (%s):\n%s" % (m.get("name", "tool"), body))
    return "\n\n".join(lines)


def ask(judge, prompt):
    cmd = ["pi", "-p", "--no-session", "--no-tools", "--no-mcp", "--model", judge, "--thinking", EFFORT]
    last = None
    for attempt in range(4):
        try:
            r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900)
            if r.returncode:
                raise ValueError("pi exited %d: %s" % (r.returncode, (r.stderr or r.stdout)[-300:]))
            m = re.search(r"\{.*\}", r.stdout, re.S)
            verdict = json.loads(m.group(0))
            for side in ("A", "B"):
                verdict[side]["score"] = float(verdict[side]["score"])
                assert 1 <= verdict[side]["score"] <= 10
            assert verdict["better"] in ("A", "B", "tie")
            return verdict, 0
        except (subprocess.TimeoutExpired, KeyError, ValueError, AttributeError, AssertionError, TypeError) as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("%s failed after 4 attempts: %s" % (judge, last))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--force", action="store_true", help="judge even if an automatic pass rule fails")
    a = ap.parse_args()
    run_dir = pathlib.Path(a.run_dir)
    from lleval.report import AUTOMATIC_GATES, score  # report imports this module
    failed = [k for k, ok in score(run_dir)["gates"].items() if k in AUTOMATIC_GATES and not ok]
    if failed and not a.force:
        raise SystemExit("not judging: automatic pass rules failed: %s (use --force to judge anyway)" % ", ".join(failed))
    meta = json.loads((run_dir / "meta.json").read_text())
    suite = Suite(meta["suite"])
    cases = {c["id"]: c for c in suite.cases}
    cand = {(r["case"], r["sample"]): r for r in map(json.loads, (run_dir / "cases.jsonl").read_text().splitlines())}
    base = {(r["case"], r["sample"]): r for r in map(json.loads, (suite.dir / "baseline.jsonl").read_text().splitlines())}
    out = run_dir / "judgments.jsonl"
    done = {(r["case"], r["sample"], r["judge"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    jobs = [(k, j) for k in sorted(cand) if cases[k[0]].get("judge") and k in base for j in JUDGES if (k[0], k[1], j) not in done]
    lock = threading.Lock()

    def one(job):
        (cid, sample), judge = job
        flip = int(hashlib.sha256(("%s|%d|%s" % (cid, sample, judge)).encode()).hexdigest(), 16) % 2 == 1
        a_t, b_t = (base[(cid, sample)], cand[(cid, sample)]) if flip else (cand[(cid, sample)], base[(cid, sample)])
        prompt = PROMPT.format(system=suite.system, rubric=cases[cid]["rubric"], a=render(a_t["transcript"]), b=render(b_t["transcript"]))
        verdict, cost = ask(judge, prompt)
        c_side, b_side = ("B", "A") if flip else ("A", "B")
        row = {"case": cid, "sample": sample, "judge": judge, "settings": SETTINGS, "candidate_slot": c_side,
               "candidate": verdict[c_side], "baseline": verdict[b_side],
               "better": {"tie": "tie", c_side: "candidate", b_side: "baseline"}[verdict["better"]],
               "reason": verdict.get("reason", ""), "cost": cost}
        with lock, open(out, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        return cid, sample, judge, cost

    total, errors = 0.0, []
    with cf.ThreadPoolExecutor(6) as ex:
        futs = [ex.submit(one, j) for j in jobs]
        for f in cf.as_completed(futs):
            try:
                cid, sample, judge, cost = f.result()
                total += cost
                print("judged %s #%d by %s ($%.4f)" % (cid, sample, judge, cost), flush=True)
            except RuntimeError as e:
                errors.append(str(e))
                print("ERROR", e, flush=True)
    print("judging: %d jobs, %d errors, cost $%.2f" % (len(jobs), len(errors), total))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
