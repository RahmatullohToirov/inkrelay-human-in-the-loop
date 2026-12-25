"""Check the boundary between arbitrary application journals and the three studies."""

from dataclasses import replace
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from inkrelay import Conflict, Journal, Review, Task
from study import recordings
from study.build import main as build
from study.corpus import ROOT
from study.desk import find, plan, score


class StudyIntegrity(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)
        self.journal = Journal(self.temp / "file with spaces.db")

    def test_score_only_checks_each_input_before_scoring(self):
        self.assertEqual(len(recordings.PINS), 5)
        for name in recordings.PINS:
            dest = self.temp / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / name).read_bytes())
        for name in recordings.PINS:
            with (
                self.subTest(name=name),
                patch.object(recordings, "ROOT", self.temp),
                patch.object(sys, "argv", ["build", "--score-only"]),
            ):
                path = self.temp / name
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "Checksum mismatch in " + name):
                    build()
                path.write_bytes(raw)

    def cli(self, command, *args):
        return subprocess.run(
            [
                sys.executable,
                "-S",
                "-m",
                "study.desk",
                command,
                str(self.journal.path),
                *args,
            ],
            capture_output=True,
            cwd=ROOT,
        )

    def test_cannot_modify_unrelated_journal(self):
        original = self.journal.create(Review([Task("a", "x")], "xy", 1))
        for run in (self.cli("show"), self.cli("decide", "0", "a", "y")):
            self.assertEqual(run.returncode, 1)
            self.assertIn(b"Expected a study journal", run.stderr)
        self.assertEqual(self.journal.read(), original)
        self.journal.decide(0, "a", "x")
        self.assertEqual(self.cli("seal", "1").returncode, 1)
        self.assertFalse(self.journal.read().sealed)

    def test_edit_and_seal_real_study(self):
        self.assertEqual(self.cli("start", "--budget", "1").returncode, 0)
        task = self.journal.read().pending[0]
        self.assertEqual(
            self.cli("decide", "0", task.key, task.prediction).returncode, 0
        )
        self.assertEqual(self.cli("seal", "1").returncode, 0)
        self.assertTrue(self.journal.read().sealed)

    def test_same_name_with_different_proposals_is_rejected(self):
        spec = plan(find("W14"), "learned", 2)
        wrong = replace(spec, tasks=spec.tasks[::-1])
        state = self.journal.restore(wrong, [(t.key, None) for t in wrong.selected])
        with self.assertRaisesRegex(Conflict, "study queue"):
            score(state)

    def test_import_requires_both_transfer_passes_in_order(self):
        spec = plan(find("W14", True), "transferred", 8, True)
        first = [(t.key, None) for t in spec.selected]
        state = self.journal.restore(spec, [*first, *reversed(first)])
        with self.assertRaisesRegex(Conflict, "order"):
            score(state, self.journal.events())
