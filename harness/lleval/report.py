"""Score runs against the pass rules and build the cross-model comparison. No model judges: every number is a check.

    python3 -m lleval.report ../results/<config-id>/<run>    writes report.md in the run dir
    python3 -m lleval.report --compare                      writes one ../results/COMPARISON-<suite>.md per suite
"""
import argparse
import json
import pathlib
from collections import defaultdict

from lleval.common import RESULTS, Suite, check_case

GATES = [  # (name, description) — thresholds agreed before the first run.
    ("no_swap", "No swap growth during the run"),
    ("gen_speed", "Writing speed >= 15 tok/s (warm scenario)"),
    ("warm_ttft", "Warm reply starts within 3 s"),
    ("search_ttft", "Reply after a ~3k-token search result starts within 15 s"),
]
AUTOMATIC_GATES = [k for k, _ in GATES]
GROUPS = {"W": "Needs the web", "M": "Needs memory", "N": "Needs no tool", "K": "Needs the clock",
          "H": "Unknowable: checks, then admits it", "T": "Multi-turn chat"}
# Suite v4 is the only suite kept (v1-v3 phased out 2026-12-26); their old runs keep
# their recorded checks (load() falls back to them when the suite dir is gone).
SUITE_GROUPS = {"v4": GROUPS}


def load(run_dir):
    rd = pathlib.Path(run_dir)
    cases_file = rd / "cases.jsonl"
    rows = [json.loads(l) for l in cases_file.read_text().splitlines()] if cases_file.exists() else []
    status = json.loads((rd / "status.json").read_text())
    # A run killed during model load has no meta.json yet; report what status.json knows.
    meta_file = rd / "meta.json"
    meta = json.loads(meta_file.read_text()) if meta_file.exists() else {"config": {"id": status.get("config", "?")}, "suite": status.get("suite", "unknown")}
    # Re-score from the saved transcripts so a fixed check applies to every past run;
    # phased-out suites (v1-v3) keep the checks recorded at run time.
    if rows:
        try:
            suite = Suite(meta["suite"])
        except (FileNotFoundError, KeyError):
            suite = None
        if suite is not None:
            cases = {c["id"]: c for c in suite.cases}
            for r in rows:
                r["checks"] = check_case(cases[r["case"]], r["transcript"], suite.tools)
    return rd, rows, status, meta


def score(run_dir):
    rd, rows, status, meta = load(run_dir)
    speed, mem = status.get("speed") or {}, status.get("memory") or {}
    by_group, by_check = defaultdict(list), defaultdict(list)
    for r in rows:
        by_group[r["group"]].append(all(r["checks"].values()))
        for k, v in r["checks"].items():
            by_check[k].append(v)
    sql = [m["content"] for r in rows for m in r["transcript"] if m["role"] == "tool" and m.get("name") in ("memory", "library", "memory_search")]
    gates = {
        "no_swap": mem.get("swap_growth_mb", 1) <= 0,
        "gen_speed": (speed.get("warm") or {}).get("predicted_per_s", 0) >= 15,
        "warm_ttft": (speed.get("warm") or {}).get("ttft_s", 99) <= 3,
        "search_ttft": (speed.get("after_search") or {}).get("ttft_s", 99) <= 15,
    }
    rate = lambda xs: sum(xs) / len(xs) if xs else None
    return {"run": str(rd), "config": meta["config"]["id"], "suite": meta["suite"], "status": status.get("state"),
            "groups": {g: rate(v) for g, v in sorted(by_group.items())}, "all": rate([v for vs in by_group.values() for v in vs]),
            "checks": {k: rate(v) for k, v in sorted(by_check.items())},
            "sql_calls": len(sql), "sql_errors": sum(t.startswith("Imladris refused") for t in sql),
            "gates": gates, "speed": speed, "memory": mem, "rows": rows}


def pct(x):
    return "-" if x is None else "%d%%" % round(100 * x)


def write_report(s):
    rd = pathlib.Path(s["run"])
    lines = ["# %s" % s["config"], "", "Run `%s`, suite %s, state `%s`." % (rd.name, s["suite"], s["status"]), "",
             "## Pass rules", "", "| Rule | Result |", "|---|---|"]
    lines += ["| %s | %s |" % (desc, "pass" if s["gates"][k] else "**FAIL**") for k, desc in GATES]
    lines += ["", "## Behavior (share of samples passing every check of their case)", "", "| Group | Pass |", "|---|---|"]
    groups = SUITE_GROUPS.get(s["suite"], GROUPS)
    lines += ["| %s %s | %s |" % (g, groups.get(g, ""), pct(v)) for g, v in s["groups"].items()]
    lines += ["| **All** | **%s** |" % pct(s["all"]), "", "By check:", ""]
    lines += ["- %s: %s" % (k, pct(v)) for k, v in s["checks"].items()]
    lines += ["", "Memory tool calls: %d, refused by Imladris: %d." % (s["sql_calls"], s["sql_errors"])]
    fails = defaultdict(list)
    for r in s["rows"]:
        for k, v in r["checks"].items():
            if not v:
                fails[r["case"]].append("%s#%d" % (k, r["sample"]))
    if fails:
        lines += ["", "Failed checks:", ""] + ["- %s: %s" % (c, ", ".join(sorted(v))) for c, v in sorted(fails.items())]
    lines += ["", "## Speed (median of repeats; times from the server's own timings)", "",
              "| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |", "|---|---|---|---|---|---|"]
    for name in ("cold", "warm", "after_search", "long_cold", "long_warm"):
        v = s["speed"].get(name)
        if v:
            lines.append("| %s | %d | %.2f s | %.2f s | %.0f | %.1f |" % (name, v["prompt_n"], v["ttft_s"], v["total_s"], v["prompt_per_s"], v["predicted_per_s"]))
    m = s["memory"]
    lines += ["", "## Memory", "", "Peak server RSS %s MB, server peak %s MB, lowest available memory %s%%, swap growth %s MB, highest pressure level %s." % (
        m.get("peak_rss_mb"), m.get("server_peak_mb") or m.get("mlx_peak_mb"), m.get("min_available_pct", m.get("min_free_pct")), m.get("swap_growth_mb"), m.get("max_pressure_level"))]
    if (rd / "vibes.jsonl").exists():
        lines += ["", "Vibes cases were recorded in vibes.jsonl; judge them with `python3 -m lleval.vibes` against another run."]
    (rd / "report.md").write_text("\n".join(lines) + "\n")
    return rd / "report.md"


def _compare_suite(suite_name, runs):
    groups = list(SUITE_GROUPS.get(suite_name, GROUPS))
    lines = ["# Model comparison (%s)" % suite_name, "", "Suite %s: automatic checks only. Group columns are the share of samples passing every check." % suite_name, "",
             "| Model | Run | Backend | Rules passed | All | %s | Write tok/s | Warm TTFT | After-search TTFT | Peak RSS | Server peak |" % " | ".join(groups),
             "|---|---|---|---|---|%s---|---|---|---|---|" % ("---|" * len(groups))]
    for rd in runs:
        s = score(rd)
        sp = s["speed"]
        lines.append("| %s | %s | %s | %d/%d | %s | %s | %s | %s s | %s s | %s MB | %s MB |" % (
            s["config"], rd.name, (json.loads((rd / "meta.json").read_text()).get("backend") or "-"), sum(s["gates"].values()), len(GATES), pct(s["all"]),
            " | ".join(pct(s["groups"].get(g)) for g in groups),
            round((sp.get("warm") or {}).get("predicted_per_s", 0), 1), (sp.get("warm") or {}).get("ttft_s", "-"),
            (sp.get("after_search") or {}).get("ttft_s", "-"), s["memory"].get("peak_rss_mb", "-"), s["memory"].get("server_peak_mb") or s["memory"].get("mlx_peak_mb", "-")))
    # Superseded suites (v1/v2) answer different questions from v3; never mix them in one table.
    out = RESULTS / ("COMPARISON-%s.md" % suite_name)
    out.write_text("\n".join(lines) + "\n")
    return out


def compare():
    by_suite = defaultdict(list)
    for p in sorted(RESULTS.glob("*/*/meta.json")):
        if (p.parent / "cases.jsonl").exists() and json.loads((p.parent / "status.json").read_text()).get("state") == "done":
            by_suite[json.loads(p.read_text()).get("suite", "v4")].append(p.parent)
    return [_compare_suite(name, by_suite[name]) for name in sorted(by_suite)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", nargs="?")
    ap.add_argument("--compare", action="store_true")
    a = ap.parse_args()
    if a.run_dir:
        print(write_report(score(a.run_dir)))
    if a.compare:
        for out in compare():
            print(out)


if __name__ == "__main__":
    main()
