import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from inkrelay import Agent, Conflict, Journal, Match, Proposal, Review, Task, transfer


class JournalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "a test #1.db"
        self.j = Journal(self.path)
        self.tasks = (Task("k", "A"), Task("l", "B"), Task("m", "A"))
        self.plan = Review(self.tasks, ("A", "B"), 2)

    def test_reopen_and_seal(self):
        self.j.create(self.plan)
        self.j.decide(0, "k", "B")
        resumed = Journal(self.path)
        self.assertEqual(resumed.read().pending, self.tasks[1:2])
        resumed.decide(1, "l", "B")
        sealed = resumed.seal(2)
        self.assertEqual(sealed.result(), dict(k="B", l="B", m="A"))
        self.assertEqual(self.j.read(), sealed)
        self.assertEqual(
            [e["action"] for e in self.j.events()[1:]], ["edit", "approve", "seal"]
        )

    def test_stale_decision_and_revision(self):
        self.j.create(self.plan)
        self.j.decide(0, "k", "A")
        with self.assertRaises(Conflict):
            self.j.decide(0, "k", "B")
        updated = self.j.decide(1, "k", "B")
        self.assertEqual(updated.answers, {"k": "B"})
        self.assertEqual(len(updated.pending), 1)
        self.assertEqual(self.j.events()[1]["label"], "A")

    def test_idempotent_after_revision(self):
        self.j.create(self.plan)
        self.j.decide(0, "k", None)
        v = self.j.decide(1, "k", "B")
        self.assertEqual(self.j.decide(0, "k", None), v)
        self.assertEqual(len(self.j.events()), 3)

    def test_abstention_is_explicit(self):
        self.j.create(self.plan)
        self.j.decide(0, "k", None)
        self.j.decide(1, "l", "A")
        self.assertIsNone(self.j.seal(2).result()["k"])
        self.assertEqual(self.j.events()[1]["action"], "abstain")

    def test_block_early_release(self):
        initial = self.j.create(self.plan)
        with self.assertRaises(Conflict):
            initial.result()
        with self.assertRaises(Conflict):
            self.j.seal(0)
        self.assertEqual(self.j.read(), initial)

    def test_zero_budget_and_seal_retry(self):
        self.j.create(Review(self.tasks, ("A", "B"), 0))
        self.assertEqual(self.j.seal(0), self.j.seal(0))
        self.assertEqual(self.j.read().result(), dict(k="A", l="B", m="A"))

    def test_sealed_is_final(self):
        self.j.create(self.plan)
        self.j.decide(0, "k", "A")
        self.j.decide(1, "l", "B")
        self.j.seal(2)
        with self.assertRaises(Conflict):
            self.j.decide(3, "l", "A")
        with self.assertRaises(Conflict):
            self.j.create(self.plan)

    def test_reject_invalid_events(self):
        self.j.create(self.plan)
        for args in ((0, "m", "A"), (0, "k", "Z"), (-1, "l", "A"), (False, "k", "B")):
            with self.assertRaises(ValueError):
                self.j.decide(*args)
        self.assertEqual(self.j.read().version, 0)

    def test_invalid_plan(self):
        for args in (
            (self.tasks, ("A",), 1),
            (self.tasks, ("A", "B"), 4),
            (self.tasks, ("A", "B"), -1),
            (self.tasks * 2, ("A", "B"), 1),
            (self.tasks, ("A", "A", "B"), 1),
            ((Task("", "A"),), ("A",), 1),
        ):
            with self.assertRaises(ValueError):
                Review(*args)

    def test_concurrent_decisions_serialize(self):
        self.j.create(self.plan)
        barrier = Barrier(2)

        def decide(label):
            barrier.wait(5)
            try:
                Journal(self.path).decide(0, "k", label)
                return True
            except Conflict:
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(decide, ("A", "B"))), 1)
        self.assertEqual(self.j.read().version, 1)

    def test_strict_transfer_gate(self):
        for gap, answers in (
            (0, {"k": "B"}),
            (-1, {"k": "B"}),
            (3, {}),
            (1, {"k": None}),
        ):
            self.assertEqual(transfer("A", "k", gap, answers), "A")
        self.assertEqual(transfer("A", "k", 1, {"k": "B"}), "B")

    def test_agent_ranking_and_approval_memory(self):
        agent = Agent(self.j, ["A", "B"])
        state = agent.propose(
            [("m", 0.1), ("k", 0.9), ("l", 0.9)], lambda x: Proposal("A", x), budget=2
        )
        self.assertEqual(state.plan.selected, self.tasks[:1] + (Task("l", "A"),))
        with self.assertRaises(Conflict):
            agent.apply([])
        self.j.decide(0, "k", "A")
        self.j.decide(1, "l", "B")
        self.j.seal(2)
        matches = [Match("B", "k", 1), Match("A", "l", 2), Match("B", "m", 1)]
        self.assertEqual(agent.apply(matches), ["A", "B", "B"])
        self.assertEqual(agent.apply(matches, edits_only=True), ["B", "B", "B"])
        with self.assertRaises(ValueError):
            agent.apply([Match("B", "unknown", 1)])
        with self.assertRaises(Conflict):
            Agent(self.j, ["x", "y"]).apply([])

    def test_agent_invalid_priority(self):
        with self.assertRaises(ValueError):
            Agent(self.j, ["A"]).propose(
                [("k", 0)], lambda x: Proposal("A", float("nan")), budget=1
            )
        self.assertFalse(self.path.exists())

    def test_rollback_mid_import_and_retry(self):
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
            CREATE TABLE history(rev INTEGER PRIMARY KEY, event TEXT NOT NULL);
            CREATE TRIGGER stop BEFORE INSERT ON history WHEN NEW.rev=2
              BEGIN SELECT RAISE(ABORT,'interruption'); END;
            """)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "interruption"):
                self.j.restore(self.plan, [("k", "A"), ("l", None)])
            self.assertEqual(
                db.execute("SELECT count(*) FROM history").fetchone()[0], 0
            )
            db.execute("DROP TRIGGER stop")
        state = self.j.restore(self.plan, [("k", "A"), ("l", None)])
        self.assertTrue(state.sealed)
        self.assertEqual(state.version, 3)
        with self.assertRaises(Conflict):
            self.j.restore(self.plan, [("k", "A"), ("l", "A")])
        self.assertEqual(self.j.read(), state)

    def test_reject_incomplete_import(self):
        with self.assertRaises(ValueError):
            self.j.restore(self.plan, [("k", None)])
        self.assertFalse(self.path.exists())

    def test_snapshot_cannot_be_edited(self):
        state = self.j.restore(self.plan, [("k", "B"), ("l", None)])
        with self.assertRaises(TypeError):
            state.answers["k"] = "A"

    def test_validate_event_history(self):
        import sqlite3
        from contextlib import closing

        self.j.restore(self.plan, [("k", "B"), ("l", None)])
        with closing(sqlite3.connect(self.path)) as db:
            for sql in (
                """UPDATE history SET event=replace(event,'["A","B"]','"AB"') WHERE rev=0""",
                "DELETE FROM history WHERE rev=1",
                "UPDATE history SET event=replace(event,'edit','approve') WHERE rev=1",
                "INSERT INTO history VALUES (4,'{}')",
                "UPDATE history SET event='{}' WHERE rev=2",
            ):
                db.execute(sql)
                db.commit()
                with self.assertRaises(ValueError):
                    self.j.read()
                db.execute("DROP TABLE history")
                self.j.restore(self.plan, [("k", "B"), ("l", None)])
