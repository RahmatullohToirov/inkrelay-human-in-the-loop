"""Adaptive nearest-class review. The scheduler sees only the candidate pool."""

from dataclasses import dataclass
from typing import Sequence

from .journal import Conflict, Journal, Review, Task


@dataclass(frozen=True)
class Query:
    key: str
    prediction: str
    rival: str
    margin: int
    distance: int


def squared(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b, strict=True))


def propose(key, distances, labels):
    i, j = sorted(range(len(labels)), key=distances.__getitem__)[:2]
    d, r = distances[i], distances[j]
    margin = ((r - d) * 1_000_000) // max(r, 1)
    return Query(key, labels[i], labels[j], margin, d)


@dataclass(frozen=True)
class Decision:
    original: str
    prediction: str
    distance: int
    source: str | None


class ActiveReview:
    """Select one query at a time from precomputed distances to known classes.

    Each item has a vector and one minimum squared distance per class in
    label order. A response updates all remaining candidates. A tie prefers
    the original prediction, then the earliest reviewed neighbor.
    """

    def __init__(
        self, labels: Sequence[str], items, *, budget, policy="adaptive", order=None
    ):
        self.labels = tuple(labels)
        if (
            len(self.labels) < 2
            or len(set(self.labels)) != len(self.labels)
            or any(not isinstance(v, str) or not v.strip() for v in self.labels)
        ):
            raise ValueError("Provide at least two distinct labels")
        self.vectors = {}
        self.distances = {}
        self.base = {}
        self._history = []
        self.policy = policy
        self.budget = budget
        width = None
        for key, vector, distances in items:
            if not isinstance(key, str) or not key.strip() or key in self.vectors:
                raise ValueError("Expected unique nonempty string keys")
            v, ds = tuple(vector), tuple(distances)
            if width is None:
                width = len(v)
            if not v or len(v) != width or not all(type(x) is int for x in v):
                raise ValueError("Use equal-length integer vectors")
            if len(ds) != len(self.labels) or any(
                type(d) is not int or d < 0 for d in ds
            ):
                raise ValueError("Expected a nonnegative squared distance per class")
            self.vectors[key] = v
            self.distances[key] = list(ds)
            self.base[key] = propose(key, ds, self.labels)
        if type(budget) is not int or not 0 <= budget <= len(self.base):
            raise ValueError("Invalid review budget")
        self.remaining = dict(self.base)
        if policy == "adaptive":
            self.order = None
        elif policy == "fixed":
            self.order = sorted(self.base, key=lambda k: self.base[k].margin)
        elif policy == "novelty":
            self.order = sorted(self.base, key=lambda k: -self.base[k].distance)
        elif policy == "ordered" and order is not None:
            self.order = list(order)
            if len(self.order) != len(self.base) or set(self.order) != set(self.base):
                raise ValueError("Order must be a permutation")
        else:
            raise ValueError("Unknown policy")

    @property
    def history(self):
        """A read-only snapshot of the accepted queries and responses."""
        return tuple(self._history)

    def next(self):
        if len(self._history) == self.budget:
            return None
        if self.order is None:
            return min(self.remaining.values(), key=lambda q: q.margin)
        return self.remaining[self.order[len(self._history)]]

    def answer(self, query, label):
        if query is None or query != self.next():
            raise Conflict("Expected the current query")
        if label is not None and label not in self.labels:
            raise ValueError("Unknown label")
        self._history.append((query, label))
        del self.remaining[query.key]
        if label is None:
            return
        cls = self.labels.index(label)
        for key, old in self.remaining.items():
            ds = self.distances[key]
            distance = squared(self.vectors[query.key], self.vectors[key])
            if distance >= ds[cls]:
                continue
            ds[cls] = distance
            # The incumbent wins a tie between classes.
            best = cls if distance < old.distance else self.labels.index(old.prediction)
            second = min((i for i in range(len(ds)) if i != best), key=ds.__getitem__)
            self.remaining[key] = Query(
                key,
                self.labels[best],
                self.labels[second],
                (ds[second] - ds[best]) * 1_000_000 // max(ds[second], 1),
                ds[best],
            )

    def predict(self, vector, distances):
        """Explain a fresh target after all requested feedback has arrived."""
        if self.next() is not None:
            raise Conflict("Review is incomplete")
        ds = tuple(distances)
        x = tuple(vector)
        if (
            len(ds) != len(self.labels)
            or any(type(d) is not int or d < 0 for d in ds)
            or not x
            or any(type(v) is not int for v in x)
            or (self.vectors and len(x) != len(next(iter(self.vectors.values()))))
        ):
            raise ValueError("Invalid target")
        d = min(ds)
        original = winner = self.labels[ds.index(d)]
        source = None
        for query, label in self._history:
            if label is not None:
                candidate = squared(x, self.vectors[query.key])
                if candidate < d:
                    d, winner, source = candidate, label, query.key
        return Decision(original, winner, d, source)

    def plan(self, *, name=""):
        """Reconstruct the completed batch including the evidence seen at each step."""
        if self.next() is not None:
            raise Conflict("Review is incomplete")
        tasks = tuple(
            Task(q.key, q.prediction, f"rival={q.rival} margin_ppm={q.margin}")
            for q, _ in self._history
        )
        return Review(tasks, self.labels, self.budget, name)

    def seal(self, journal: Journal, *, name=""):
        """Store the exact queries and their then-current suggestions atomically."""
        return journal.restore(
            self.plan(name=name),
            ((q.key, v) for q, v in self._history),
        )
