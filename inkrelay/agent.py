"""Adapt any classifier that returns a label and a review priority."""

from dataclasses import dataclass
from math import isfinite
from typing import Callable, Iterable, TypeVar
from .journal import Journal, Review, Task, Conflict, transfer

T = TypeVar("T")


@dataclass(frozen=True)
class Proposal:
    label: str
    priority: float
    evidence: str = ""


@dataclass(frozen=True)
class Match:
    """One new prediction and the closest source example from the original batch."""

    prediction: str
    source: str
    distance_advantage: float


class Agent:
    """Pause once per batch. Reopening the journal never re-runs the classifier."""

    def __init__(self, journal: Journal, labels: Iterable[str]):
        self.journal = journal
        self.labels = tuple(labels)

    def propose(
        self,
        items: Iterable[tuple[str, T]],
        predict: Callable[[T], Proposal],
        *,
        budget: int,
        name: str = "",
    ):
        ranked = []
        for key, value in items:
            proposal = predict(value)
            if not isfinite(proposal.priority):
                raise ValueError("Nonfinite priority")
            ranked.append(
                (proposal.priority, Task(key, proposal.label, proposal.evidence))
            )
        ranked.sort(key=lambda t: -t[0])
        return self.journal.create(
            Review(tuple(task for _, task in ranked), self.labels, budget, name)
        )

    def apply(self, items: Iterable[Match], *, edits_only=False):
        state = self.journal.read()
        if state.plan.labels != self.labels:
            raise Conflict("Different label space")
        if not state.sealed:
            raise Conflict("Review is not sealed")
        base = {t.key: t.prediction for t in state.plan.tasks}
        memory = {
            key: value
            for key, value in state.answers.items()
            if not edits_only or value != base[key]
        }
        result = []
        for item in items:
            if (
                item.source not in base
                or item.prediction not in self.labels
                or not isfinite(item.distance_advantage)
            ):
                raise ValueError("Invalid match")
            result.append(
                transfer(item.prediction, item.source, item.distance_advantage, memory)
            )
        return result
