"""Independent counts, simulations and validation of two-pass imports."""

from collections import Counter
from importlib.util import find_spec
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from inkrelay import Journal
from study.build import recorded
from study.corpus import ALPHABET, EXTRA, ROOT, parse
from study.desk import replay, score
from study.evaluate import effect, values
from study.noise import distribution, sweep
from study.shift import families, frozen, RANKS, records, shift_outputs


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = records()
        cls.model = json.loads((ROOT / "results/transfer/model.json").read_bytes())

    def test_disjoint_character_tasks_cover_source(self):
        self.assertEqual(len(set(EXTRA)), 45)
        self.assertTrue(set(ALPHABET).isdisjoint(EXTRA))
        extra = parse(alphabet=EXTRA)
        self.assertEqual(len(extra), 5400)
        self.assertEqual(len([g for g in extra if g.writer.startswith("trn")]), 3600)
        self.assertEqual(
            [p["writer"] for p in self.pages], [p["writer"] for p in recorded()]
        )
        for page in self.pages:
            for j, part in enumerate(("first", "second"), 1):
                raw = [
                    g
                    for g in extra
                    if g.writer.endswith(page["writer"]) and g.session == j
                ]
                self.assertEqual(
                    [g.label for g in raw], [a["truth"] for a in page[part]]
                )
                self.assertCountEqual([g.label for g in raw], EXTRA)
                for glyph, row in zip(raw, page[part], strict=True):
                    self.assertEqual(json.loads(json.dumps(glyph.ink)), row["ink"])

    def test_regenerate_transfer_outputs(self):
        for filename, text in shift_outputs(self.model, self.pages):
            self.assertEqual(text.encode(), (ROOT / filename).read_bytes(), filename)

    @unittest.skipUnless(find_spec("numpy"), "Model fitting requires NumPy")
    def test_frozen_and_refit_scores_without_targets(self):
        from study.model import priorities

        for name, model in [("transferred", frozen()), ("refitted", self.model)]:
            for p in self.pages:
                first = [
                    {k: r[k] for k in ("margin", "features", "d")} for r in p["first"]
                ]
                ranks = priorities(first, model)
                self.assertEqual(ranks["learned"], p["order"][name])
                self.assertEqual(
                    [r["benefit"] for r in first], [r[name] for r in p["first"]]
                )

    def test_independent_headline_counts(self):
        self.assertEqual(frozen()["examples"], 2080)
        self.assertEqual(self.model["examples"], 1800)
        self.assertEqual(
            sum(r["pred"] == r["truth"] for p in self.pages for r in p["second"]), 661
        )
        gains = {}
        for name, expected in {
            "transferred": (100, 26, 1),
            "refitted": (118, 25, 2),
            "margin": (96, 18, 1),
            "novelty": (71, 22, 2),
        }.items():
            gains[name] = []
            direct = rescues = regressions = 0
            for p in self.pages:
                chosen = set(p["order"][name][:8])
                direct += sum(
                    p["first"][i]["pred"] != p["first"][i]["truth"] for i in chosen
                )
                net = 0
                for b in p["second"]:
                    if not b["closer"] or b["closer"][0] not in chosen:
                        continue
                    label = p["first"][b["closer"][0]]["truth"]
                    delta = (label == b["truth"]) - (b["pred"] == b["truth"])
                    rescues += delta > 0
                    regressions += delta < 0
                    net += delta
                gains[name].append(net)
            self.assertEqual((direct, rescues, regressions), expected)
        gaps = [
            x - y for x, y in zip(gains["transferred"], gains["refitted"], strict=True)
        ]
        self.assertEqual(
            (sum(gaps), sum(x > 0 for x in gaps), gaps.count(0)), (2, 6, 9)
        )

    def test_every_budget_reconstructed(self):
        from study.evaluate import trajectory

        for p in self.pages:
            curves = trajectory(p)
            for policy in RANKS:
                for k in range(46):
                    answers = {
                        i: p["first"][i]["truth"] for i in p["order"][policy][:k]
                    }
                    self.assertEqual(
                        sum(c["delta"] for c in effect(p, answers)),
                        curves[policy][k][3],
                    )

    def test_one_correct_approval_can_hurt(self):
        p = next(p for p in self.pages if p["writer"] == "W33")
        a = p["first"][18]
        self.assertEqual(a["truth"], a["pred"])
        self.assertEqual(
            effect(p, {18: a["truth"]}),
            [dict(index=36, source=18, before="Ü", after="0", truth="Ü", delta=-1)],
        )

    def test_breakdown_partitions(self):
        for policy in RANKS:
            rows = [r for r in families(self.pages) if r["policy"] == policy]
            self.assertEqual(sum(r["selected"] for r in rows), 160)
            self.assertEqual(
                sum(r["net"] for r in rows),
                sum(r["rescued"] - r["broken"] for r in rows),
            )

    def test_all_binary_review_patterns(self):
        for p in self.pages:
            scores = values(p)
            for policy in RANKS:
                ids = p["order"][policy][:8]
                pairs = [(scores[i][3], scores[i][5]) for i in ids]
                expected = Counter()
                for mask in product([False, True], repeat=8):
                    labels = {
                        i: p["first"][i]["pred" if accept else "truth"]
                        for i, accept in zip(ids, mask)
                    }
                    delta = sum(row["delta"] for row in effect(p, labels))
                    expected[delta] += 25 ** sum(mask) * 75 ** (8 - sum(mask))
                self.assertEqual(distribution(pairs, 25), dict(expected))

    def test_unchecked_endpoints_and_mass(self):
        sweep_rows = sweep(self.pages, RANKS)
        for name in RANKS:
            selected = [r for r in sweep_rows if r["policy"] == name]
            a, b = selected[0]["net"], selected[-1]["net"]
            for row in selected:
                self.assertAlmostEqual(row["net"], a + (b - a) * row["unchecked"] / 100)
                self.assertAlmostEqual(row["worse"] + row["tied"] + row["better"], 20)
        with self.assertRaises(ValueError):
            distribution([], 101)

    def export(self):
        p = next(p for p in self.pages if p["writer"] == "W14")
        return dict(
            schema="inkrelay/2",
            task="transfer",
            writer="W14",
            policy="transferred",
            budget=8,
            answers=[
                [i, None, p["first"][i]["truth"]] for i in p["order"]["transferred"][:8]
            ],
        )

    def test_replay_two_pass(self):
        with TemporaryDirectory() as d:
            j = Journal(Path(d) / "pass.db")
            state = replay(self.export(), j)
            self.assertTrue(state.sealed)
            self.assertEqual(state.version, 17)
            r = score(j.read(), j.events())
            self.assertEqual((r["before"], r["after"], r["matched"]), (32, 35, 8))
            self.assertEqual(r["revision"]["gained"], 8)
            self.assertEqual(r["revision"]["initial_page_two_gain"], 0)

    def test_reject_mixed_exports_before_writing(self):
        with TemporaryDirectory() as d:
            dest = Path(d) / "test.db"
            invalid = self.export()
            invalid["answers"][-1][2] = "Z"
            for data in [
                invalid,
                self.export() | {"policy": "margin"},
                self.export() | {"schema": "inkrelay/1"},
                self.export() | {"task": "letters"},
                self.export() | {"budget": 7},
            ]:
                with self.assertRaises(ValueError):
                    replay(data, Journal(dest))
                self.assertFalse(dest.exists())
