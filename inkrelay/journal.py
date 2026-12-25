"""One immutable ranked batch per SQLite journal."""

from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sqlite3
from collections.abc import Mapping
from types import MappingProxyType


class Conflict(RuntimeError):
    """The submitted revision, item or phase no longer matches the journal."""


@dataclass(frozen=True)
class Task:
    key: str
    prediction: str
    evidence: str = ""


@dataclass(frozen=True)
class Review:
    tasks: tuple[Task, ...]
    labels: tuple[str, ...]
    budget: int
    name: str = ""

    def __post_init__(self):
        object.__setattr__(self, "tasks", tuple(self.tasks))
        object.__setattr__(self, "labels", tuple(self.labels))
        if not isinstance(self.name, str):
            raise ValueError("Invalid batch name")
        if type(self.budget) is not int or not 0 <= self.budget <= len(self.tasks):
            raise ValueError("Budget outside batch")
        if not self.labels or any(
            type(x) is not str or not x.strip() for x in self.labels
        ):
            raise ValueError("Use nonempty string labels")
        if len(set(self.labels)) != len(self.labels):
            raise ValueError("Duplicate labels")
        if len({t.key for t in self.tasks}) != len(self.tasks):
            raise ValueError("Duplicate item")
        for t in self.tasks:
            if (
                type(t.key) is not str
                or not t.key.strip()
                or t.prediction not in self.labels
                or not isinstance(t.evidence, str)
            ):
                raise ValueError("Invalid proposal")

    @property
    def selected(self):
        return self.tasks[: self.budget]


def transfer(prediction, source, gap, feedback):
    """Use one explicitly reviewed example only if it beats the base distance."""
    label = feedback.get(source)
    return label if gap > 0 and label is not None else prediction


@dataclass(frozen=True)
class Snapshot:
    plan: Review
    version: int
    sealed: bool
    answers: Mapping[str, str | None]

    @property
    def pending(self):
        return tuple(t for t in self.plan.selected if t.key not in self.answers)

    def result(self):
        if not self.sealed:
            raise Conflict("Seal the review before consuming the batch")
        return {t.key: self.answers.get(t.key, t.prediction) for t in self.plan.tasks}


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False)


def _decision(selected, key, label, labels):
    if not isinstance(key, str) or key not in selected:
        raise ValueError("Item outside review budget")
    if label is not None and label not in labels:
        raise ValueError("Unknown label")
    action = (
        "abstain"
        if label is None
        else ("approve" if label == selected[key] else "edit")
    )
    return {"action": action, "key": key, "label": label}


class Journal:
    """The caller supplies the expected revision on every write.

    An identical retry at the same revision is a no-op. Each earlier action
    remains visible even if an answer is revised before sealing.
    """

    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def _connection(self, create=False, write=False):
        mode = "rwc" if create else "rw" if write else "ro"
        uri = self.path.resolve().as_uri() + "?mode=" + mode
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE" if create or write else "BEGIN")
            yield db

    def create(self, plan: Review):
        return self._initialize(plan, [])

    def restore(self, plan: Review, decisions):
        """Import an ordered stream of (key, label) pairs and seal atomically."""
        selected = {t.key: t.prediction for t in plan.selected}
        events = [_decision(selected, k, v, plan.labels) for k, v in decisions]
        if {e["key"] for e in events} != set(selected):
            raise ValueError("Incomplete review")
        return self._initialize(plan, [*events, {"action": "seal"}])

    def _initialize(self, plan, events):
        with self._connection(create=True) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS history (rev INTEGER PRIMARY KEY, event TEXT NOT NULL)"
            )
            if db.execute("SELECT 1 FROM history").fetchone():
                raise Conflict("Journal already exists")
            db.executemany(
                "INSERT INTO history VALUES(?,?)",
                ((i, encode(e)) for i, e in enumerate([asdict(plan), *events])),
            )
            return self._load(db)[0]

    @staticmethod
    def _load(db):
        entries = []
        for rev, raw in db.execute("SELECT rev,event FROM history ORDER BY rev"):
            if rev != len(entries):
                raise ValueError("Nonconsecutive journal revisions")
            entries.append(json.loads(raw))
        if not entries:
            raise ValueError("Missing journal plan")
        try:
            p = entries[0]
            if set(p) != {"tasks", "labels", "budget", "name"} or not all(
                isinstance(p[k], list) for k in ("tasks", "labels")
            ):
                raise ValueError("Malformed journal plan")
            plan = Review(
                tuple(Task(**t) for t in p["tasks"]),
                tuple(p["labels"]),
                p["budget"],
                p["name"],
            )
            selected = {t.key: t.prediction for t in plan.selected}
            answers = {}
            sealed = False
            for e in entries[1:]:
                if sealed:
                    raise ValueError("Event after seal")
                if e == {"action": "seal"}:
                    if set(answers) != set(selected):
                        raise ValueError("Incomplete sealed batch")
                    sealed = True
                    continue
                if e != _decision(selected, e["key"], e["label"], plan.labels):
                    raise ValueError("Inconsistent journal action")
                answers[e["key"]] = e["label"]
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Malformed journal entry") from exc
        return Snapshot(
            plan, len(entries) - 1, sealed, MappingProxyType(answers)
        ), entries

    def read(self):
        with self._connection() as db:
            return self._load(db)[0]

    def events(self):
        with self._connection() as db:
            return self._load(db)[1]

    def decide(self, version, key, label):
        """A prediction confirms it, a different label edits it, None abstains."""
        return self._record(version, key, label, seal=False)

    def seal(self, version):
        return self._record(version, None, None, seal=True)

    def _record(self, version, key, label, seal):
        if type(version) is not int or version < 0:
            raise ValueError("Invalid version")
        with self._connection(write=True) as db:
            state, events = self._load(db)
            if seal:
                event = {"action": "seal"}
            else:
                selected = {t.key: t.prediction for t in state.plan.selected}
                event = _decision(selected, key, label, state.plan.labels)
            if version < state.version and events[version + 1] == event:
                return state
            if state.version != version:
                raise Conflict(f"Stale revision. Current revision is {state.version}")
            if state.sealed:
                raise Conflict("Journal already sealed")
            if seal and state.pending:
                raise Conflict("Resolve all selected items before sealing")
            db.execute("INSERT INTO history VALUES(?,?)", (version + 1, encode(event)))
            return self._load(db)[0]
