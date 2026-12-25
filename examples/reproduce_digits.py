"""Reproduce the main digit comparison directly from the TSV, using NumPy only."""

import csv
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def distances(x, y):
    return (x * x).sum(axis=1)[:, None] + (y * y).sum(axis=1) - 2 * (x @ y.T)


def select(q, labels, initial, within, adaptive):
    """Select eight pool positions and reveal exactly one reference on each round."""
    current = initial[q].copy()
    selected = []
    for _ in range(8):
        nearest = np.sort(current, axis=1)[:, :2]
        gaps = (nearest[:, 1] - nearest[:, 0]) * 1000000 // np.maximum(nearest[:, 1], 1)
        gaps[selected] = 1000001
        i = int(gaps.argmin())
        selected.append(i)
        if adaptive:
            label = labels[q[i]]
            current[:, label] = np.minimum(current[:, label], within[q, i])
    return selected


def experiment(path):
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    features = [f"{axis}{j:02}" for j in range(16) for axis in "xy"]
    x = np.asarray([[row[k] for k in features] for row in rows], dtype=np.int64)
    labels = np.asarray([int(row["label"]) for row in rows])
    galleries = np.array([r["source"] if r["role"] == "gallery" else "" for r in rows])
    groups = sorted({r["group"] for r in rows if r["role"] == "pool"})
    results = {}
    for source in ("uji", "pen"):
        correct = [0, 0, 0]
        count = 0
        for group in groups:
            pool = [
                i
                for i, r in enumerate(rows)
                if r["group"] == group and r["role"] == "pool"
            ]
            targets = [
                i
                for i, r in enumerate(rows)
                if r["group"] == group and r["role"] == "target"
            ]
            batch = pool + targets
            assert len(pool) == 50 and not set(pool) & set(targets)
            count += len(targets)
            base = np.stack(
                [
                    distances(x[batch], x[(galleries == source) & (labels == k)]).min(
                        axis=1
                    )
                    for k in range(10)
                ],
                axis=1,
            )
            within = distances(x[batch], x[pool])
            q = np.arange(len(pool))
            t = np.arange(len(pool), len(batch))
            frozen = base[t].argmin(axis=1)
            original = base[t].min(axis=1)
            correct[0] += int(np.sum(frozen == labels[targets]))
            for j, adaptive in enumerate([True, False], 1):
                ids = select(q, labels[pool], base[q], within[q], adaptive)
                reviewed = within[t][:, ids]
                nearest = reviewed.argmin(axis=1)
                final = np.where(
                    reviewed.min(axis=1) < original, labels[pool][ids][nearest], frozen
                )
                correct[j] += int(np.sum(final == labels[targets]))
        results[source] = (count, *correct)
    return results


if __name__ == "__main__":
    results = experiment(ROOT / "data/digit-paths.tsv")
    print("gallery  targets  original  adaptive  fixed")
    for source, counts in results.items():
        print(source, *counts, sep="\t")
    if results != {"uji": (2798, 2551, 2716, 2718), "pen": (2798, 2747, 2763, 2764)}:
        raise SystemExit("Mismatch against the published eight-review comparison")
