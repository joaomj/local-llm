"""Score suite-v6.1 runs; --compare pits v6.1 against v6 (same cases).

    python3 -m lleval.report61 <run-dir>     writes report.md in the run dir
    python3 -m lleval.report61 --compare     writes ../results/COMPARISON-v61.md

Scoring itself is suite-agnostic (lleval.report6.score); this module only
labels the suite and widens the comparison to v6 runs, which is the point
of v6.1: same questions, measures 1-4 switched on.
"""
import argparse
import json
import pathlib

from lleval.report6 import GROUPS, RESULTS, pct, score, write_report


def compare():
    runs = []
    for p in sorted(RESULTS.glob("*/*/meta.json")):
        try:
            meta = json.loads(p.read_text())
        except Exception:
            continue
        if meta.get("suite") in ("v6", "v6.1") and (p.parent / "cases.jsonl").exists():
            st = p.parent / "status.json"
            if st.exists() and json.loads(st.read_text()).get("state") == "done":
                runs.append(p.parent)
    groups = list(GROUPS)
    lines = ["# Model comparison (suites v6 and v6.1, Finrod stub)", "",
             "v6.1 = v6 cases with scope-free recall, verbatim user words, the tool-call "
             "budget/duplicate cache, and the pinned-passage retry switched on. "
             "Group columns are the share of samples passing every check of their cases.", "",
             "| Model | Suite | Run | Gates | All | %s | Write tok/s | Peak RSS | Swap MB |" % " | ".join(groups),
             "|---|---|---|---:|---:|%s|---:|---:|---:|" % "|".join(["---:"] * len(groups))]
    for rd in runs:
        s = score(rd)
        sp = s["speed"]
        lines.append("| %s | %s | %s | %d/3 | %s | %s | %s | %s MB | %s |" % (
            s["config"], (s["meta"].get("suite") or "?"), rd.name, sum(s["gates"].values()), pct(s["all"]),
            " | ".join(pct(s["groups"].get(g)) for g in groups),
            round((sp.get("warm") or {}).get("tok_per_s", 0) or 0, 1),
            s["memory"].get("peak_rss_mb", "-"), s["memory"].get("swap_growth_mb", "-")))
    scored = []
    for rd in runs:
        s = score(rd)
        scored.append((s["config"] + "@" + (s["meta"].get("suite") or "?"), s))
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
    out = RESULTS / "COMPARISON-v61.md"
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
