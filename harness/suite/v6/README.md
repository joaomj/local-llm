# Suite v6 — the envisioned environment, emulated harness-side

Suite v6 answers the same question as v5 — can this candidate work as
Finrod's local model? — but against the **desired end state** of Finrod
and Imladris, emulated inside this repo. It does not require unmerged
branches in either project, and it changes no code outside `local-llm`.

What is emulated, and where (`lleval/finrod_stub6.py`):

- **Memory is a single `recall` tool** (`memory_recall`), not the
  eight-tool family and not one tool per scope: scope is the
  `saved_only` parameter, enforced in the harness engine below the
  model (personal recall never returns saved rows and vice versa).
  Taint follows the parameter — saved material taints the exchange,
  the owner's own rows do not (a harness-side patch of Finrod's
  prefix-based taint; drop it when Finrod taints by scope). The engine
  cleans the query server-side (filler words dropped, a synonym table,
  relative dates resolved against the frozen clock, short terms searched
  by substring) and returns wide, labelled passages. Hardcoded lists are
  deliberate here: the harness measures frozen behaviour; it does not
  serve users. (In Imladris itself the same lists are flagged provisional
  stopgaps — see that repo's `docs/second-brain.md`.) The model sees
  exactly four tools: `clock`, `web_search`, `web_fetch`, `memory_recall`.
- **The web layer is the envisioned wrapper**: `web_search(query)` takes
  one input (objective and result count are filled in by the wrapper;
  the Exa dump is trimmed to deduplicated, length-capped page blocks),
  and `web_fetch(url)` opens one address. The patch replaces
  `finrod.core.build_web_tools` for the duration of a v6 run and mirrors
  Finrod's canary/egress guardrails. When Finrod adopts this shape,
  delete the patch and v6 measures the real thing again.

Everything else is v5 unchanged: a real Finrod `Core` (prompt, tools,
trust rules, history, delivery) imported from the synced checkout,
fixture Exa/Imladris backends, frozen clock (Thu 2026-11-26 19:30 CST,
which the recall engine's relative dates also use), speed/memory gates.

## Cases and checks (60)

v5's 54 cases carried over, with memory checks rewritten for `recall`
tool names, the list/search-then-open cases rewritten as one-call cases,
and six additions: relative-date recall (M12), synonym wording (M13),
acronym mixed with long terms (M14), ambiguous name (M15), a
missing-detail case that should ask (T10), and a messy duplicated web
dump that exercises trimming (W08).

Memory cases carry a `gold` list (source ids that contain the answer).
The new `retrieved_gold` check scores whether recall actually returned
one of them, separating "couldn't find it" from "found it, answered
wrong" — reported per check in `report6.py`, alongside the usual groups.

Known deliberate loss: recency browsing (`list_items`) has no equivalent
in the envisioned tool set, so no v6 case asks for it.

## Run

```bash
./run6.sh <config-id>
python3 -m lleval.report6 ../results/<id>/<run>
python3 -m lleval.report6 --compare
```

Code: `lleval/finrod_stub6.py` (engines + checks), `lleval/collect6.py`
(Mac runner), `lleval/report6.py`. Tests: `tests/test_suite_v6.py`
under Finrod's venv.
