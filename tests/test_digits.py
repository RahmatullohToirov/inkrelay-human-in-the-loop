"""Checks of the second collection and sequential feedback, including independent scoring."""

from collections import Counter
from dataclasses import replace
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from inkrelay import ActiveReview, Conflict, Journal
from study.corpus import ROOT
from study.desk import replay, score
from study.digits import session, recorded_digits, ranked, results_for
from study.pen import read_split, vector

RESULTS = ROOT / "results/digits"


def rows(name):
    with (RESULTS / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


class Protocol(unittest.TestCase):
    def make(self, policy="adaptive"):
        return ActiveReview(
            ("A", "B"),
            [("a", [1], [9, 10]), ("b", [2], [8, 10]), ("c", [20], [6, 10])],
            budget=2,
            policy=policy,
        )

    def test_feedback_reorders_queries(self):
        agent = self.make()
        self.assertEqual(agent.next().key, "a")
        agent.answer(agent.next(), "A")
        self.assertEqual(agent.next().key, "c")
        agent.answer(agent.next(), "B")
        self.assertIsNone(agent.next())
        result = agent.predict([19], [7, 8])
        self.assertEqual(
            (result.original, result.prediction, result.source), ("A", "B", "c")
        )

    def test_history_is_a_snapshot(self):
        agent = self.make()
        agent.answer(agent.next(), "A")
        first = agent.history
        self.assertIsInstance(first, tuple)
        with self.assertRaises(Conflict):
            agent.plan()
        agent.answer(agent.next(), None)
        self.assertEqual(len(first), 1)
        self.assertEqual(len(agent.plan().tasks), 2)

    def test_fixed_selection_updates_hint(self):
        agent = self.make("fixed")
        agent.answer(agent.next(), "B")
        self.assertEqual((agent.next().key, agent.next().prediction), ("b", "B"))

    def test_skip_never_teaches(self):
        agent = self.make()
        agent.answer(agent.next(), None)
        self.assertEqual(agent.next().key, "b")
        agent.answer(agent.next(), None)
        self.assertIsNone(agent.predict([1], [4, 8]).source)

    def test_ties_and_budget(self):
        agent = self.make("fixed")
        first = agent.next()
        agent.answer(first, "B")
        with self.assertRaises(Conflict):
            agent.answer(first, "B")
        with self.assertRaises(ValueError):
            agent.answer(agent.next(), "C")
        with self.assertRaises(Conflict):
            agent.predict([5], [2, 4])
        agent.answer(agent.next(), "A")
        self.assertEqual(agent.predict([0], [1, 9]).prediction, "A")
        with self.assertRaises(Conflict):
            agent.answer(None, "A")
        with self.assertRaises(ValueError):
            agent.predict([0, 1], [1, 9])

    def test_earlier_memory_wins_tie(self):
        agent = ActiveReview(
            "AB", [("x", [0], [10, 12]), ("y", [2], [4, 7])], budget=2, policy="fixed"
        )
        agent.answer(agent.next(), "B")
        agent.answer(agent.next(), "A")
        self.assertEqual(agent.predict([1], [8, 10]).source, "x")

    def test_validate_inputs(self):
        for args in [
            [("a", [0], [-1, 2])],
            [("a", [0], [1, 2]), ("a", [0], [1, 2])],
            [("a", [0], [1])],
            [("a", [0.5], [2, 3])],
            [("a", [], [1, 2])],
            [("a", [0], [2, 3]), ("b", [1, 2], [3, 4])],
        ]:
            with self.assertRaises(ValueError):
                ActiveReview("AB", args, budget=1)
        with self.assertRaises(ValueError):
            ActiveReview("AB", [], budget=1)
        with self.assertRaises(ValueError):
            ActiveReview("AB", [], budget=0, policy="ordered", order=["x"])

    def test_journal_suggestions_reflect_previous_feedback(self):
        with TemporaryDirectory() as folder:
            journal = Journal(Path(folder) / "a.db")
            agent = self.make("fixed")
            with self.assertRaises(Conflict):
                agent.seal(journal)
            self.assertFalse(journal.path.exists())
            for _ in range(2):
                agent.answer(agent.next(), "B")
            state = agent.seal(journal)
            self.assertEqual(
                [e["action"] for e in journal.events()[1:]], ["edit", "approve", "seal"]
            )
            self.assertEqual(state, journal.read())


class DigitData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = recorded_digits()
        cls.queries = [
            json.loads(row)
            for row in (RESULTS / "queries.jsonl").read_bytes().splitlines()
        ]

    def test_source_and_held_out_identity(self):
        train = read_split("tra")
        test = read_split("tes")
        self.assertEqual((len(train), len(test)), (7494, 3498))
        self.assertEqual(len({g for g, _, _, _ in train}), 30)
        self.assertEqual(len(self.pages), 14)
        self.assertEqual(sum(len(p["targets"]) for p in self.pages), 2798)
        seen = set()
        lookup = {(f"D{g:02}", s): (label, ink) for g, s, label, ink in test}
        for p in self.pages:
            self.assertEqual(len(p["pool"]), 50)
            self.assertLess(p["pool"][-1]["sample"], p["targets"][0]["sample"])
            for row in p["pool"] + p["targets"]:
                key = (p["writer"], row["sample"])
                self.assertNotIn(key, seen)
                seen.add(key)
                label, ink = lookup[key]
                self.assertEqual(row["truth"], label)
                self.assertEqual(row["x"], vector(ink))
                self.assertEqual(json.loads(json.dumps(ink)), row["ink"])
        self.assertEqual(seen, set(lookup))

    def test_portable_table_and_duplicate_check(self):
        with (ROOT / "data/digit-paths.tsv").open(encoding="utf-8") as f:
            table = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual(
            Counter((r["source"], r["role"]) for r in table),
            {
                ("uji", "gallery"): 800,
                ("pen", "gallery"): 7494,
                ("pen", "pool"): 700,
                ("pen", "target"): 2798,
            },
        )
        ids = {(r["source"], r["group"], r["sample"]) for r in table}
        self.assertEqual(len(ids), 11792)
        columns = [f"{axis}{i:02}" for i in range(16) for axis in "xy"]
        gallery = {
            tuple(int(r[k]) for k in columns) for r in table if r["role"] == "gallery"
        }
        for p in self.pages:
            pool = {tuple(r["x"]) for r in p["pool"]}
            self.assertFalse(gallery & pool)
            for r in p["targets"]:
                self.assertNotIn(tuple(r["x"]), pool)
                self.assertNotIn(tuple(r["x"]), gallery)

    def test_corrupt_split_rejected(self):
        with TemporaryDirectory() as folder:
            file = Path(folder) / "test.zip"
            with ZipFile(file, "w") as z:
                z.writestr("pendigits-orig.tes", b"invalid")
            with self.assertRaisesRegex(ValueError, "checksum"):
                read_split("tes", file)

    def test_translation_scale_and_degenerate(self):
        self.assertEqual(vector([[(6, 8)]]), [0] * 32)
        self.assertEqual(vector([[(0, 0), (3, 4)]]), vector([[(10, 5), (16, 13)]]))
        self.assertEqual(vector([[(1, 1), (1, 1), (1, 2)]])[-2:], [0, 500])

    def test_recompute_trajectory_without_hidden_labels(self):
        lookup = {p["writer"]: p for p in self.pages}
        self.assertEqual(len(self.queries), 168)
        for case in self.queries:
            g = case["gallery"]
            p = lookup[case["writer"]]
            masked = [{k: r[k] for k in ("sample", "x", g)} for r in p["pool"]]
            truth = {str(r["sample"]): r["truth"] for r in p["pool"]}
            stream = session(masked, g, case["policy"])
            for expected in case["queries"]:
                q = stream.next()
                self.assertEqual(vars(q), expected)
                stream.answer(
                    q, q.prediction if case["feedback"] == "unchecked" else truth[q.key]
                )
            self.assertIsNone(stream.next())

    def test_steps_reconcile_with_all_nonrandom_budget_curves(self):
        steps = rows("steps.tsv")
        self.assertEqual(len(steps), 168 * 8)
        self.assertEqual(
            len(
                {
                    tuple(
                        r[k]
                        for k in ("gallery", "policy", "feedback", "writer", "step")
                    )
                    for r in steps
                }
            ),
            len(steps),
        )
        net = Counter()
        for row in steps:
            g, k, m = (row[f] for f in ("gallery", "policy", "feedback"))
            net[g, k, m, int(row["step"])] += int(row["correct"])
            self.assertGreaterEqual(
                int(row["changed"]), int(row["fixes"]) + int(row["losses"])
            )
        for r in rows("budgets.tsv"):
            g, k, m, n = (r[f] for f in ("gallery", "policy", "feedback", "budget"))
            if 1 <= int(n) <= 8 and k != "random":
                self.assertEqual(
                    net[g, k, m, int(n)],
                    {"uji": 2551, "pen": 2747}[g] + int(float(r["net"])),
                )

    def test_intermediate_loss_and_recovery_do_not_inflate_final_score(self):
        page = {
            "writer": "example",
            "pool": [
                {"sample": 1, "x": [3]},
                {"sample": 2, "x": [1]},
                {"sample": 3, "x": [0]},
            ],
            "targets": [{"sample": 4, "x": [0], "uji": [16, 25], "truth": "0"}],
        }
        stream = ActiveReview(
            "01",
            [(str(t["sample"]), t["x"], [5, 10]) for t in page["pool"]],
            budget=3,
            policy="fixed",
        )
        for label in ("1", None, "0"):
            stream.answer(stream.next(), label)
        report = results_for(page, "uji", stream.history)
        self.assertEqual(report["changes"], [])
        self.assertEqual([r["after"] for r in report["steps"]], [0, 0, 1])
        self.assertEqual([r["losses"] for r in report["steps"]], [1, 0, 0])
        self.assertEqual([r["fixes"] for r in report["steps"]], [0, 0, 1])

    def test_independent_target_recount(self):
        lookup = {p["writer"]: p for p in self.pages}
        summary = {
            (r["writer"], r["gallery"], r["policy"], r["feedback"]): r
            for r in rows("by-writer.tsv")
        }
        counts = Counter()
        for case in self.queries:
            w, g, k, m = (case[i] for i in ("writer", "gallery", "policy", "feedback"))
            p = lookup[w]
            source = {str(a["sample"]): a for a in p["pool"]}
            chosen = [(source[q["key"]], q["prediction"]) for q in case["queries"]]
            counts.clear()
            for target in p["targets"]:
                initial = min(range(10), key=target[g].__getitem__)
                options = [(target[g][initial], str(initial))]
                for row, pred in chosen:
                    d = sum(
                        (a - b) ** 2 for a, b in zip(row["x"], target["x"], strict=True)
                    )
                    options.append((d, pred if m == "unchecked" else row["truth"]))
                final = min(options, key=lambda pair: pair[0])[1]
                counts[
                    (final == target["truth"]) - (str(initial) == target["truth"])
                ] += 1
            reported = summary[w, g, k, m]
            self.assertEqual(
                (counts[1], counts[-1]),
                (float(reported["rescued"]), float(reported["broken"])),
            )

    def test_summary_and_controls(self):
        data = json.loads((RESULTS / "summary.json").read_bytes())
        self.assertEqual(
            (data["uji"]["baseline"], data["pen"]["baseline"]), (2551, 2747)
        )
        self.assertEqual(data["uji"]["different_sets"], 12)
        self.assertEqual(data["uji"]["paired"]["mean"], -2 / 14)
        self.assertEqual(
            [int(r["difference"]) for r in rows("pools.tsv") if r["gallery"] == "uji"],
            [-2, 5, 9, 5, 16],
        )
        b = rows("budgets.tsv")
        self.assertEqual(len(b), 816)
        for r in b:
            self.assertEqual(float(r["net"]), float(r["rescued"]) - float(r["broken"]))
            if r["budget"] == "0":
                self.assertEqual(float(r["net"]), 0)

    def test_random_order(self):
        pool = self.pages[0]["pool"]
        keys = set()
        for seed in range(32):
            order = tuple(k for k, _ in ranked(pool, "uji", "random", seed=seed))
            self.assertEqual(len(set(order)), 50)
            keys.add(order)
        self.assertEqual(len(keys), 32)

    def test_library_matches_replay(self):
        p = self.pages[0]
        agent = session(p["pool"], "uji", "adaptive")
        for label in "94711124":
            agent.answer(agent.next(), label)
        correct = 0
        for r in p["targets"]:
            result = agent.predict(r["x"], r["uji"])
            correct += result.prediction == r["truth"]
        self.assertEqual(correct, 196)
        self.assertEqual(results_for(p, "uji", agent.history)["after"], correct)

    def export(self):
        return dict(
            schema="inkrelay/3",
            writer="D01",
            gallery="uji",
            policy="adaptive",
            task="digits",
            budget=8,
            answers=[
                [str(i), v]
                for i, v in zip([44, 48, 40, 16, 10, 21, 41, 19], "94711124")
            ],
        )

    def test_wrong_archived_rival_is_rejected(self):
        with TemporaryDirectory() as folder:
            state = replay(self.export(), Journal(Path(folder) / "digits.db"))
            first, *rest = state.plan.tasks
            wrong = replace(
                state.plan, tasks=(replace(first, evidence="rival=0"), *rest)
            )
            with self.assertRaisesRegex(Conflict, "proposal"):
                score(replace(state, plan=wrong))

    def test_digit_import_and_stale_branch(self):
        with TemporaryDirectory() as folder:
            j = Journal(Path(folder) / "test.db")
            stale = self.export()
            stale["answers"][1][1] = "0"
            for data in [
                stale,
                self.export() | {"writer": "W99"},
                self.export() | {"gallery": "bad"},
                self.export() | {"policy": "fixed"},
                self.export() | {"budget": 7},
            ]:
                with self.assertRaises(ValueError):
                    replay(data, j)
                self.assertFalse(j.path.exists())
            state = replay(self.export(), j)
            self.assertEqual(score(state), score(j.read()))
            self.assertEqual(
                (score(state)["before"], score(state)["after"]), (152, 196)
            )
