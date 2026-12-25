"""Tests that require NumPy. The main replay suite uses the standard library."""

import json
from unittest import TestCase, skipUnless
from importlib.util import find_spec
from study.build import recorded
from study.corpus import ROOT


@skipUnless(find_spec("numpy"), "Full model tests require NumPy")
class ModelTests(TestCase):
    def test_margin_and_duplicate_tie(self):
        import numpy as np
        from study.model import panel
        from study.corpus import Glyph

        g = Glyph("tst_UJI_W14", 1, "b", [[(3, 7)]])
        out = panel(
            [g], np.array([[0, 0]]), np.array([[0, 0, 0]]), np.array(["a", "a", "b"])
        )["first"][0]
        self.assertEqual((out["pred"], out["rival"], out["margin"]), ("a", "b", 0))

    def test_distance_matches_scalar(self):
        import numpy as np
        from study.model import distances

        x = np.array([[0, 0], [1, -3], [5, 12]])
        y = np.array([[-3, 2], [6, 4]])
        self.assertEqual(
            distances(x, y).tolist(),
            [[sum((p - q) ** 2 for p, q in zip(a, b)) for b in y] for a in x],
        )

    def test_ranking_without_labels_or_future(self):
        from study.model import priorities

        model = json.loads((ROOT / "results/model.json").read_bytes())
        for p in recorded():
            first = [{k: r[k] for k in ("features", "margin", "d")} for r in p["first"]]
            self.assertEqual(priorities(first, model), p["order"])

    def test_distinct_views(self):
        from study.model import raster
        from study.corpus import Glyph

        a, b = [
            raster(Glyph("w", 1, "a", [[(30, y), (40, y + 10)]])) for y in [60, 100]
        ]
        self.assertTrue((a[:280] == b[:280]).all())
        self.assertFalse((a[280:] == b[280:]).all())
