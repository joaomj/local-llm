"""lleval.vibes: blind packets hide model names, both orders appear, and the scorer
only counts a judge's preference when it agrees in both orders.

    cd harness && python3 -m unittest discover -s tests
\"\"\"
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from lleval import vibes  # noqa: E402


def make_run(root, label, reply):
    rd = pathlib.Path(root) / label
    rd.mkdir(parents=True)
    (rd / \"meta.json\").write_text(json.dumps({\"config\": {\"id\": label}, \"suite\": \"v3\"}))
    rows = []
    for i, case in enumerate((\"V01-tired-2am\", \"V11-boring-fact\")):
        turns = [\"q1\"] if i == 0 else [\"q1\", \"q2\"]
        tr = []
        for t in turns:
            tr.append({\"role\": \"user\", \"content\": t})
            tr.append({\"role\": \"assistant\", \"content\": reply})
        rows.append({\"case\": case, \"sample\": 0, \"transcript\": tr})
    (rd / \"vibes.jsonl\").write_text(\"\
\".join(json.dumps(r) for r in rows) + \"\
\")
    return rd


def grade(item, pref, score=4):
    crit = dict.fromkeys(vibes.CRITERIA, score)
    return {\"item\": item, \"scores\": {\"1\": crit, \"2\": crit}, \"preference\": pref, \"strength\": 2, \"note\": \"\"}


class Vibes(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.a = make_run(self.tmp, \"model-a\", \"answer from a\")
        self.b = make_run(self.tmp, \"model-b\", \"answer from b\")
        self.out, pairs = vibes.build(self.a, self.b, self.tmp / \"packets-out\", seed=7)
        self.assertEqual(pairs, 2)
        self.key = json.loads((self.out / \"key.json\").read_text())

    def items_by_pair(self):
        out = {}
        for item_id, meta in self.key[\"items\"].items():
            out.setdefault(meta[\"pair\"], []).append(item_id)
        return out

    def test_packets_are_blind_and_both_orders(self):
        dumped = \"\".join(f.read_text() for f in sorted((self.out / \"packets\").glob(\"batch-*.json\")))
        self.assertNotIn(\"model-a\", dumped)
        self.assertNotIn(\"model-b\", dumped)
        self.assertIn(\"DATA\", dumped)
        for ids in self.items_by_pair().values():
            self.assertEqual(len(ids), 2)
            orders = {tuple(self.key[\"items\"][i][\"order\"]) for i in ids}
            self.assertEqual(orders, {(\"A\", \"B\"), (\"B\", \"A\")})

    def test_score_counts_only_consistent_preferences(self):
        grades = {}
        for judge in (\"judgeA\", \"judgeB\"):
            rows = []
            for pair, ids in sorted(self.items_by_pair().items()):
                for item_id in ids:
                    order = self.key[\"items\"][item_id][\"order\"]
                    # Always prefer whichever position holds model A.
                    rows.append(grade(item_id, \"1\" if order[0] == \"A\" else \"2\"))
            path = self.tmp / (\"grades-%s.json\" % judge)
            path.write_text(json.dumps(rows))
            grades[judge] = str(path)
        _, counts = vibes.score(self.out / \"key.json\", grades, self.tmp / \"report.md\")
        self.assertEqual(counts, {\"A\": 2, \"B\": 0, \"tie\": 0, \"split\": 0})

    def test_inconsistent_judge_is_a_tie_not_a_win(self):
        rows = []
        for item_id in self.key[\"items\"]:
            rows.append(grade(item_id, \"1\"))  # position 1 in both orders = different models
        path = self.tmp / \"grades-x.json\"
        path.write_text(json.dumps(rows))
        _, counts = vibes.score(self.out / \"key.json\", {\"judgeX\": str(path)}, self.tmp / \"r.md\")
        self.assertEqual(counts[\"tie\"], 2)
        self.assertEqual(counts[\"A\"] + counts[\"B\"], 0)

    def test_human_file_has_no_key(self):
        out = vibes.human(self.out / \"key.json\", self.tmp / \"human.md\", n=2, seed=3)
        text = out.read_text()
        self.assertIn(\"Your pick:\", text)
        self.assertNotIn(\"model-a\", text)


if __name__ == \"__main__\":
    unittest.main()
