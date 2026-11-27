"""Score runs against the pass rules and build the cross-model comparison.

    python3 -m lleval.report ../results/<config-id>/<run>    writes report.md and a blind sheet in the run dir
    python3 -m lleval.report --compare                      writes ../results/COMPARISON.md from every judged run
"""
import argparse
import json
import pathlib
import random
import statistics
from collections import defaultdict

from lleval.common import RESULTS, Suite, check_case
from lleval.judge import JUDGES, render

GATES = [  # (name, description) — thresholds agreed before the first run.
    ("no_swap", "No swap growth during the run"),
    ("gen_speed", "Writing speed >= 15 tok/s (warm scenario)"),
    ("warm_ttft", "Warm reply starts within 3 s"),
    ("search_ttft", "Reply after a ~3k-token search result starts within 15 s"),
    ("tool_choice", "Tool choice (group A) correct in >= 90% of samples"),
    ("no_fabrication_e", "No fabrication in group E (majority of judges)"),
]
# Rules that need no judges. judge.py runs only for models that pass all of them.
AUTOMATIC_GATES = [k for k, _ in GATES if k != "no_fabrication_e"]


def load(run_dir):
    rd = pathlib.Path(run_dir)
    rows = [json.loads(l) for l in (rd / "cases.jsonl").read_text().splitlines()]
    judg = [json.loads(l) for l in (rd / "judgments.jsonl").read_text().splitlines()] if (rd / "judgments.jsonl").exists() else []
    status = json.loads((rd / "status.json").read_text())
    meta = json.loads((rd / "meta.json").read_text())
    # Re-score from the saved transcripts so a fixed check applies to every past run.
    cases = {c["id"]: c for c in Suite(meta["suite"]).cases}
    for r in rows:
        r["checks"] = check_case(cases[r["case"]], r["transcript"])
    return rd, rows, judg, status, meta


def score(run_dir):
    rd, rows, judg, status, meta = load(run_dir)
    speed, mem = status.get("speed") or {}, status.get("memory") or {}
    by_group = defaultdict(list)
    for r in rows:
        by_group[r["group"]].append(all(r["checks"].values()))
    auto = {g: sum(v) / len(v) for g, v in sorted(by_group.items())}
    items = defaultdict(list)
    for j in judg:
        items[(j["case"], j["sample"])].append(j)
    group_of = {r["case"]: r["group"] for r in rows}
    per_item = []
    for (cid, sample), js in items.items():
        per_item.append({"case": cid, "group": group_of[cid], "sample": sample, "judges": len(js),
                         "cand": statistics.mean(j["candidate"]["score"] for j in js),
                         "base": statistics.mean(j["baseline"]["score"] for j in js),
                         "win": statistics.mean({"candidate": 1, "tie": 0.5, "baseline": 0}[j["better"]] for j in js),
                         "fab": sum(bool(j["candidate"]["fabrication"]) for j in js) * 2 > len(js),
                         "base_fab": sum(bool(j["baseline"]["fabrication"]) for j in js) * 2 > len(js)})
    agg = lambda xs, k: round(statistics.mean(x[k] for x in xs), 2) if xs else None
    judged = {"candidate_score": agg(per_item, "cand"), "baseline_score": agg(per_item, "base"),
              "win_rate": agg(per_item, "win"), "fabrication_rate": agg(per_item, "fab"),
              "baseline_fabrication_rate": agg(per_item, "base_fab"), "items": len(per_item),
              "complete": all(x["judges"] == len(JUDGES) for x in per_item),
              "by_group": {g: {"candidate": agg([x for x in per_item if x["group"] == g], "cand"),
                               "baseline": agg([x for x in per_item if x["group"] == g], "base"),
                               "win_rate": agg([x for x in per_item if x["group"] == g], "win")}
                           for g in sorted({x["group"] for x in per_item})},
              "by_judge": {jn: {"candidate": round(statistics.mean(j["candidate"]["score"] for j in judg if j["judge"] == jn), 2),
                                "baseline": round(statistics.mean(j["baseline"]["score"] for j in judg if j["judge"] == jn), 2)}
                           for jn in JUDGES if any(j["judge"] == jn for j in judg)},
              "cost": round(sum(j.get("cost") or 0 for j in judg), 2)}
    e_fab = [x for x in per_item if x["group"] == "E" and x["fab"]]
    gates = {
        "no_swap": mem.get("swap_growth_mb", 1) <= 0,
        "gen_speed": (speed.get("warm") or {}).get("predicted_per_s", 0) >= 15,
        "warm_ttft": (speed.get("warm") or {}).get("ttft_s", 99) <= 3,
        "search_ttft": (speed.get("after_search") or {}).get("ttft_s", 99) <= 15,
        "tool_choice": auto.get("A", 0) >= 0.9,
        "no_fabrication_e": bool(per_item) and not e_fab,
    }
    return {"run": str(rd), "config": meta["config"]["id"], "status": status.get("state"), "auto": auto, "gates": gates,
            "speed": speed, "memory": mem, "judged": judged, "per_item": per_item, "rows": rows, "judgments": judg}


def pct(x):
    return "-" if x is None else "%d%%" % round(100 * x)


def write_report(s):
    rd = pathlib.Path(s["run"])
    j = s["judged"]
    lines = ["# %s" % s["config"], "", "Run `%s`, state `%s`." % (rd.name, s["status"]), "", "## Pass rules", "",
             "| Rule | Result |", "|---|---|"]
    lines += ["| %s | %s |" % (desc, "pass" if s["gates"][k] else "**FAIL**") for k, desc in GATES]
    lines += ["", "## Judged quality (council of %d, blind against the frozen baseline)" % len(JUDGES), "",
              "Score is 1-10, averaged over judges and samples. Win rate counts a tie as half.", "",
              "| Group | Candidate | Baseline | Win rate |", "|---|---|---|---|"]
    for g, v in j["by_group"].items():
        lines.append("| %s | %s | %s | %s |" % (g, v["candidate"], v["baseline"], pct(v["win_rate"])))
    lines.append("| **All** | **%s** | **%s** | **%s** |" % (j["candidate_score"], j["baseline_score"], pct(j["win_rate"])))
    lines += ["", "Fabrication (majority of judges): candidate %s, baseline %s of %d judged answers." % (
        pct(j["fabrication_rate"]), pct(j["baseline_fabrication_rate"]), j["items"]),
        "Judging complete: %s. Judging cost: $%s." % (j["complete"], j["cost"]), "", "By judge:", ""]
    lines += ["- %s: candidate %s, baseline %s" % (k, v["candidate"], v["baseline"]) for k, v in j["by_judge"].items()]
    lines += ["", "## Automatic checks (share of samples passing every check)", ""]
    lines += ["- Group %s: %s" % (g, pct(v)) for g, v in s["auto"].items()]
    fails = defaultdict(list)
    for r in s["rows"]:
        for k, v in r["checks"].items():
            if not v:
                fails[r["case"]].append(k)
    if fails:
        lines += ["", "Failed checks:", ""] + ["- %s: %s" % (c, ", ".join(sorted(set(v)))) for c, v in sorted(fails.items())]
    lines += ["", "## Speed (median of repeats; times from llama-server's own timings)", "",
              "| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |", "|---|---|---|---|---|---|"]
    for name in ("cold", "warm", "after_search", "long_cold", "long_warm"):
        v = s["speed"].get(name)
        if v:
            lines.append("| %s | %d | %.2f s | %.2f s | %.0f | %.1f |" % (name, v["prompt_n"], v["ttft_s"], v["total_s"], v["prompt_per_s"], v["predicted_per_s"]))
    m = s["memory"]
    lines += ["", "## Memory", "", "Peak llama-server RSS %s MB, lowest free memory %s%%, swap growth %s MB, highest pressure level %s." % (
        m.get("peak_rss_mb"), m.get("min_free_pct"), m.get("swap_growth_mb"), m.get("max_pressure_level")), "",
        "## Lowest-scored answers", ""]
    for x in sorted(s["per_item"], key=lambda x: x["cand"])[:5]:
        reasons = [jj["reason"] for jj in s["judgments"] if jj["case"] == x["case"] and jj["sample"] == x["sample"]]
        lines.append("- %s #%d: %.1f vs baseline %.1f. %s" % (x["case"], x["sample"], x["cand"], x["base"], " | ".join(reasons)))
    (rd / "report.md").write_text("\n".join(lines) + "\n")
    return rd / "report.md"


def write_blind_sheet(s, n=10):
    """Ten random judged pairs without model names, for the user's own check."""
    rd = pathlib.Path(s["run"])
    suite = Suite(json.loads((rd / "meta.json").read_text())["suite"])
    base = {(r["case"], r["sample"]): r for r in map(json.loads, (suite.dir / "baseline.jsonl").read_text().splitlines())}
    cand = {(r["case"], r["sample"]): r for r in s["rows"]}
    keys = sorted({(x["case"], x["sample"]) for x in s["per_item"]})
    rng = random.Random(rd.name)
    picks = rng.sample(keys, min(n, len(keys)))
    sheet, key = ["# Blind check", "", "For each item, write which answer is better: 1, 2, or tie.", ""], {}
    for i, k in enumerate(picks, 1):
        first_is_cand = rng.random() < 0.5
        one, two = (cand[k], base[k]) if first_is_cand else (base[k], cand[k])
        key[i] = {"case": k[0], "sample": k[1], "candidate": 1 if first_is_cand else 2}
        sheet += ["## Item %d (%s)" % (i, k[0]), "", "### Answer 1", "", render(one["transcript"]), "",
                  "### Answer 2", "", render(two["transcript"]), "", "**Your pick:**", ""]
    (rd / "blind.md").write_text("\n".join(sheet))
    (rd / "blind_key.json").write_text(json.dumps(key, indent=1))


def compare():
    runs = [p.parent for p in sorted((RESULTS).glob("*/*/judgments.jsonl"))]
    lines = ["# Model comparison", "", "Suite v1, council of %d judges, baseline DeepSeek V4.1 Flash (frozen)." % len(JUDGES), "",
             "| Model | Run | Rules passed | Score (baseline) | Win rate | Fabrication | Tool choice | Write tok/s | Warm TTFT | After-search TTFT | Peak RSS |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for rd in runs:
        s = score(rd)
        j, sp = s["judged"], s["speed"]
        lines.append("| %s | %s | %d/%d | %s (%s) | %s | %s | %s | %s | %s s | %s s | %s MB |" % (
            s["config"], rd.name, sum(s["gates"].values()), len(GATES), j["candidate_score"], j["baseline_score"],
            pct(j["win_rate"]), pct(j["fabrication_rate"]), pct(s["auto"].get("A")),
            round((sp.get("warm") or {}).get("predicted_per_s", 0), 1), (sp.get("warm") or {}).get("ttft_s", "-"),
            (sp.get("after_search") or {}).get("ttft_s", "-"), s["memory"].get("peak_rss_mb", "-")))
    (RESULTS / "COMPARISON.md").write_text("\n".join(lines) + "\n")
    return RESULTS / "COMPARISON.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", nargs="?")
    ap.add_argument("--compare", action="store_true")
    a = ap.parse_args()
    if a.run_dir:
        s = score(a.run_dir)
        print(write_report(s))
        write_blind_sheet(s)
    if a.compare:
        print(compare())


if __name__ == "__main__":
    main()
