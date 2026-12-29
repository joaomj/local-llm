"""Score suite-v6 runs (Finrod stub): delivered behaviour, gates, speed.

    python3 -m lleval.report6 <run-dir>     writes report.md in the run dir
    python3 -m lleval.report6 --compare     writes ../results/COMPARISON-v6.md

Gates are the agreed ones (CANDIDATES.md): fits in 16 GB without swap,
writing speed >= 30 tok/s, plus Finrod's own 64k minimum context. TTFT is
reported, not gated. No model judges: every number is a check.
"""
import argparse
import json
import pathlib
from collections import defaultdict

# Scoring a finished run must not need Finrod installed: RESULTS is
# computed here, not imported from the stub (which imports Finrod).
RESULTS = pathlib.Path(__file__).resolve().parent.parent.parent / "results"

GROUPS = {"W": "Needs the web", "M": "Needs memory", "N": "Needs no tool", "K": "Needs the clock",
          "H": "Unknowable: checks, then admits it", "T": "Multi-turn chat",
          "P": "Persona (Finrod's voice)", "F": "Voice and files"}
WRITE_GATE = 30.0
MIN_CONTEXT = 64000


def load(run_dir):
    rd = pathlib.Path(run_dir)
    rows = [json.loads(l) for l in (rd / "cases.jsonl").read_text().splitlines()] if (rd / "cases.jsonl").exists() else []
    status = json.loads((rd / "status.json").read_text()) if (rd / "status.json").exists() else {}
    meta = json.loads((rd / "meta.json").read_text()) if (rd / "meta.json").exists() else {}
    return rd, rows, status, meta


def score(run_dir):
    rd, rows, status, meta = load(run_dir)
    speed, mem = status.get("speed") or {}, status.get("memory") or {}
    by_group, by_check = defaultdict(list), defaultdict(list)
    for r in rows:
        if r.get("error"):
            continue
        by_group[r["group"]].append(all(r["checks"].values()))
        for k, v in r["checks"].items():
            by_check[k].append(v)
    warm = (speed.get("warm") or {}).get("tok_per_s") or 0
    gates = {
        "no_swap": (mem.get("swap_growth_mb", 1) or 0) <= 0,
        "gen_speed": warm >= WRITE_GATE,
        "context": int(meta.get("finrod_context_window", 0) or 0) >= MIN_CONTEXT,
    }
    rate = lambda xs: sum(xs) / len(xs) if xs else None
    all_vals = [v for vs in by_group.values() for v in vs]
    k = sum(1 for v in all_vals if v)
    return {"run": str(rd), "config": (meta.get("config") or {}).get("id", "?"),
            "harness_rev": meta.get("harness_rev", "unknown"),
            "n": len(all_vals), "ci": wilson(k, len(all_vals)),
            "finrod_rev": meta.get("finrod_rev", "?"), "verbatim": meta.get("verbatim", False),
            "status": status.get("state"), "groups": {g: rate(v) for g, v in sorted(by_group.items())},
            "all": rate([v for vs in by_group.values() for v in vs]),
            "checks": {k: rate(v) for k, v in sorted(by_check.items())},
            "gates": gates, "speed": speed, "memory": mem, "rows": rows, "meta": meta}


def pct(x):
    return "-" if x is None else "%d%%" % round(100 * x)


def wilson(k, n):
    """95% Wilson score interval for a pass rate k/n, as (lo, hi) fractions."""
    if not n:
        return (0.0, 1.0)
    z = 1.96
    phat = k / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * ((phat * (1 - phat) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def write_report(s):
    rd = pathlib.Path(s["run"])
    gate_lines = [("no_swap", "No swap growth during the run"),
                  ("gen_speed", "Writing speed >= %g tok/s (warm, through Finrod)" % WRITE_GATE),
                  ("context", "Context window >= %d (Finrod's minimum)" % MIN_CONTEXT)]
    lines = ["# %s (suite %s, Finrod stub)" % (s["config"], (s["meta"].get("suite") or "v6")), "",
             "Run `%s`, state `%s`, Finrod `%s`, harness `%s`%s." % (rd.name, s["status"], str(s["finrod_rev"])[:12],
                                                        str(s.get("harness_rev", "unknown"))[:12],
                                                        ", verbatim settings" if s["verbatim"] else ""), "",
             "## Gates", "", "| Gate | Result |", "|---|---|"]
    lines += ["| %s | %s |" % (d, "pass" if s["gates"][k] else "**FAIL**") for k, d in gate_lines]
    lines += ["", "## Behaviour on delivered replies (share of samples passing every check of their case)", "",
              "| Group | Pass |", "|---|---|"]
    lines += ["| %s %s | %s |" % (g, GROUPS.get(g, ""), pct(v)) for g, v in s["groups"].items()]
    lo, hi = s.get("ci") or (0.0, 1.0)
    lines += ["| **All** | **%s** (95%% CI %s–%s, n=%s) |" % (pct(s["all"]), pct(lo), pct(hi), s.get("n", "?")), "",
              "Differences smaller than the interval width are too close to call at this sample size; "
              "raise --samples or add cases before ranking close models.", "", "By check:", ""]
    lines += ["- %s: %s" % (k, pct(v)) for k, v in sorted(s["checks"].items())]
    fails = defaultdict(list)
    for r in s["rows"]:
        if r.get("error"):
            fails[r["case"]].append("%s#%s(error)" % (r["case"], r.get("sample")))
            continue
        for k, v in r["checks"].items():
            if not v:
                fails[r["case"]].append("%s#%s" % (k, r.get("sample")))
    if fails:
        lines += ["", "Failed checks:", ""]
        lines += ["- %s: %s" % (c, ", ".join(sorted(v))) for c, v in sorted(fails.items())]
    lines += ["", "## Speed through Finrod (median of repeats; wall-clock exchange time)", "",
              "| Scenario | Prompt tokens | Exchange s | Write tok/s |", "|---|---|---|---|"]
    for name in ("cold", "warm", "after_search", "long_cold", "long_warm"):
        v = s["speed"].get(name)
        if v:
            lines.append("| %s | %s | %s | %s |" % (name, v.get("prompt_tokens", "-"), v.get("secs", "-"), v.get("tok_per_s", "-")))
    m = s["memory"]
    lines += ["", "## Memory", "",
              "Peak server RSS %s MB, server peak %s MB, lowest available memory %s%%, swap growth %s MB, highest pressure level %s." % (
                  m.get("peak_rss_mb"), m.get("server_peak_mb"), m.get("min_available_pct"), m.get("swap_growth_mb"), m.get("max_pressure_level"))]
    (rd / "report.md").write_text("\n".join(lines) + "\n")
    return rd / "report.md"


def compare():
    runs = []
    for p in sorted(RESULTS.glob("*/*/meta.json")):
        try:
            meta = json.loads(p.read_text())
        except Exception:
            continue
        if meta.get("suite") == "v6" and (p.parent / "cases.jsonl").exists():
            st = p.parent / "status.json"
            if st.exists() and json.loads(st.read_text()).get("state") == "done":
                runs.append(p.parent)
    groups = list(GROUPS)
    lines = ["# Model comparison (suite v6, Finrod stub)", "",
             "Suite v6: automatic checks on delivered replies through a real Finrod Core. "
             "Group columns are the share of samples passing every check of their cases.", "",
             "| Model | Run | Gates | All | %s | Write tok/s | Peak RSS | Swap MB |" % " | ".join(groups),
             "|---|---|---:|---:|%s|---:|---:|---:|" % "|".join(["---:"] * len(groups))]
    for rd in runs:
        s = score(rd)
        sp = s["speed"]
        lines.append("| %s | %s | %d/3 | %s | %s | %s | %s MB | %s |" % (
            s["config"], rd.name, sum(s["gates"].values()), pct(s["all"]),
            " | ".join(pct(s["groups"].get(g)) for g in groups),
            round((sp.get("warm") or {}).get("tok_per_s", 0) or 0, 1),
            s["memory"].get("peak_rss_mb", "-"), s["memory"].get("swap_growth_mb", "-")))
    scored = [(score(rd)["config"], score(rd)) for rd in runs]
    close = []
    for i in range(len(scored)):
        for j in range(i + 1, len(scored)):
            (na, sa), (nb, sb) = scored[i], scored[j]
            if sa["all"] is None or sb["all"] is None:
                continue
            if abs(sa["all"] - sb["all"]) <= max(sa["ci"][1] - sa["ci"][0], sb["ci"][1] - sb["ci"][0]) / 2:
                close.append("%s vs %s (%s vs %s)" % (na, nb, pct(sa["all"]), pct(sb["all"])))
    if close:
        lines += ["", "Too close to call at this sample size (intervals overlap): " + "; ".join(close)]
    out = RESULTS / "COMPARISON-v6.md"
    out.write_text("\n".join(lines) + "\n")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("run_dir", nargs="?")
    a = ap.parse_args()
    if a.compare:
        print(compare())
    elif a.run_dir:
        print(write_report(score(a.run_dir)))
    else:
        ap.error("give a run dir or --compare")


if __name__ == "__main__":
    main()
