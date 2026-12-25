"""Exact sensitivity to accepting an unchecked suggestion at the fixed budget."""

from collections import defaultdict
from .evaluate import BUDGET, values


def distribution(pairs, percent):
    """Integer probability mass per net change with denominator 100**len(pairs)."""
    if type(percent) is not int or not 0 <= percent <= 100:
        raise ValueError("Expected an integer percentage")
    counts = {0: 1}
    for ideal, accepted in pairs:
        updated = defaultdict(int)
        for total, count in counts.items():
            updated[total + ideal] += count * (100 - percent)
            updated[total + accepted] += count * percent
        counts = {k: v for k, v in updated.items() if v}
    return counts


def sweep(pages, policies):
    rows = []
    contributions = [values(page) for page in pages]
    for policy in policies:
        pairs = [
            [(items[i][3], items[i][5]) for i in page["order"][policy][:BUDGET]]
            for page, items in zip(pages, contributions, strict=True)
        ]
        for percent in range(0, 101, 5):
            net = worse = better = tied = 0
            for group in pairs:
                for delta, count in distribution(group, percent).items():
                    net += count * delta
                    if delta < 0:
                        worse += count
                    elif delta > 0:
                        better += count
                    else:
                        tied += count
            scale = 100**BUDGET
            rows.append(
                dict(
                    policy=policy,
                    unchecked=percent,
                    net=net / scale,
                    worse=worse / scale,
                    tied=tied / scale,
                    better=better / scale,
                )
            )
    return rows
