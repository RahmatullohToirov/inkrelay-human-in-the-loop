import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from inkrelay import Journal, Agent, Match
from study.build import outputs, recorded
from study.corpus import ALPHABET, ROOT, parse
from study.desk import replay, score
from study.evaluate import contrast, effect, trajectory
from study.sensitivity import controls


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = recorded()
        cls.sample = next(p for p in cls.pages if p["writer"] == "W14")

    def test_replay_archive(self):
        model = json.loads((ROOT / "results/model.json").read_bytes())
        for name, text in outputs(model, self.pages):
            self.assertEqual((ROOT / name).read_bytes(), text.encode(), name)

    def test_writer_split_and_session_integrity(self):
        glyphs = parse()
        train = {g.writer[-3:] for g in glyphs if g.writer.startswith("trn")}
        test = {g.writer[-3:] for g in glyphs if g.writer.startswith("tst")}
        self.assertEqual((len(train), len(test), len(glyphs)), (40, 20, 6240))
        self.assertFalse(train & test)
        self.assertEqual(test, {p["writer"] for p in self.pages})
        for p in self.pages:
            for s, key in enumerate(("first", "second"), 1):
                page = [
                    g for g in glyphs if g.writer[-3:] == p["writer"] and g.session == s
                ]
                self.assertEqual([g.label for g in page], [r["truth"] for r in p[key]])
                self.assertEqual(sorted(g.label for g in page), sorted(ALPHABET))
                for g, r in zip(page, p[key], strict=True):
                    self.assertEqual(json.loads(json.dumps(g.ink)), r["ink"])

    def test_baseline_and_paired_findings_independent(self):
        self.assertEqual(
            [
                sum(a["truth"] == a["pred"] for page in self.pages for a in page[k])
                for k in ("first", "second")
            ],
            [678, 634],
        )

        def gain(p, policy):
            selected = p["order"][policy][:8]
            return sum(
                (p["first"][r["owner"]]["truth"] == r["truth"])
                - (r["pred"] == r["truth"])
                for r in p["second"]
                if r["owner"] in selected and r["gap"] > 0
            )

        pairs = [(gain(p, "learned"), gain(p, "margin")) for p in self.pages]
        self.assertEqual(tuple(map(sum, zip(*pairs))), (33, 30))
        self.assertEqual(
            contrast([x - y for x, y in pairs]),
            dict(mean=0.15, low=-0.4, high=0.7, wins=5, ties=9, losses=6),
        )

    def test_order_uses_only_rank_field(self):
        for p in self.pages:
            for k, name, direction in [
                ("learned", "benefit", -1),
                ("novelty", "d", -1),
                ("margin", "margin", 1),
            ]:
                self.assertEqual(
                    p["order"][k],
                    sorted(range(52), key=lambda i: direction * p["first"][i][name]),
                )

    def test_coverage_and_bound(self):
        for p in self.pages:
            c = trajectory(p)
            for policy, path in c.items():
                self.assertEqual(path[0], (0,) * 6)
                self.assertEqual(path[-1], c["learned"][-1])
                for k, row in enumerate(path):
                    self.assertAlmostEqual(row[3], row[1] - row[2])
                    self.assertLessEqual(row[3], c["oracle"][k][3] + 1e-10)
                    self.assertAlmostEqual(c["random"][k][3], path[-1][3] * k / 52)

    def test_additive_matches_joint_intervention_all_budgets(self):
        for p in self.pages:
            c = trajectory(p)
            for policy, order in p["order"].items():
                for k in range(53):
                    labels = {i: p["first"][i]["truth"] for i in order[:k]}
                    self.assertEqual(
                        sum(r["delta"] for r in effect(p, labels)), c[policy][k][3]
                    )

    def test_exact_uniform_expectation_at_every_budget(self):
        from study.evaluate import summarize

        _, curves, _ = summarize(self.pages)
        totals = next(
            row for row in curves if row["policy"] == "margin" and row["budget"] == 52
        )
        for row in curves:
            if row["policy"] == "random":
                for col in (
                    "direct",
                    "rescued",
                    "broken",
                    "net",
                    "edits_only",
                    "accept_all",
                ):
                    self.assertEqual(row[col], totals[col] * row["budget"] / 52)

    def test_alternative_match(self):
        for p in self.pages:
            for row in p["second"]:
                self.assertEqual(bool(row["closer"]), row["gap"] > 0)
                if row["closer"]:
                    self.assertEqual(row["closer"][0], row["owner"])
        panel = controls(self.pages)
        self.assertEqual(len(panel), 24)
        self.assertEqual(
            [
                r["net"]
                for r in panel
                if r["policy"] == "learned" and r["scoring"] == "exact"
            ],
            [33, 24, 33, 25],
        )

    def export(self):
        p = self.sample
        return dict(
            schema="inkrelay/1",
            writer="W14",
            policy="learned",
            budget=8,
            answers=[[i, p["first"][i]["truth"]] for i in p["order"]["learned"][:8]],
        )

    def test_web_to_journal(self):
        with TemporaryDirectory() as folder:
            j = Journal(Path(folder) / "desk.sqlite")
            result = score(replay(self.export(), j))
            self.assertEqual((result["before"], result["after"]), (32, 36))
            p = self.sample
            matches = [Match(r["pred"], str(r["owner"]), r["gap"]) for r in p["second"]]
            for edits, expected in ((False, 36), (True, 34)):
                labels = Agent(j, ALPHABET).apply(matches, edits_only=edits)
                self.assertEqual(
                    sum(
                        r["truth"] == v
                        for r, v in zip(p["second"], labels, strict=True)
                    ),
                    expected,
                )

    def test_abstain_everywhere(self):
        data = self.export()
        for e in data["answers"]:
            e[1] = None
        with TemporaryDirectory() as folder:
            result = score(replay(data, Journal(Path(folder) / "test.db")))
            self.assertEqual(result["changes"], [])
            self.assertEqual(result["abstained"], 8)

    def test_invalid_import_leaves_no_db(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "test.db"
            for field, value in (
                ("schema", "bad"),
                ("task", "digits"),
                ("budget", 9),
                ("policy", "oracle"),
                ("writer", "W01"),
                ("answers", [[0, "x"]] * 8),
            ):
                with self.assertRaises(ValueError):
                    replay(self.export() | {field: value}, Journal(dest))
                self.assertFalse(dest.exists())

    def test_corrupt_archive(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "broken.zip"
            dest.write_bytes(b"corrupted source")
            with self.assertRaisesRegex(ValueError, "digest"):
                parse(dest)
