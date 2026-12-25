"""Score exact counterfactuals from recorded predictions, without NumPy."""

from random import Random
from inkrelay import transfer

BUDGET = 8
POLICIES = ("learned", "margin", "novelty", "random", "oracle")
METRICS = ("direct", "rescued", "broken", "net", "edits_only", "accept_all")


def effect(page, answers):
    """answers maps zero-based first-page indices to reviewed labels or None."""
    changes = []
    for j, t in enumerate(page["second"]):
        after = transfer(t["pred"], t["owner"], t["gap"], answers)
        if after != t["pred"]:
            delta = int(after == t["truth"]) - int(t["pred"] == t["truth"])
            changes.append(
                dict(
                    index=j,
                    source=t["owner"],
                    before=t["pred"],
                    after=after,
                    truth=t["truth"],
                    delta=delta,
                )
            )
    return changes


def values(page):
    """One contribution per possible review, reusing the same transfer implementation."""
    rows = []
    for i, a in enumerate(page["first"]):
        edits = int(a["truth"] != a["pred"])
        changes = effect(page, {i: a["truth"]})
        rescued = sum(c["delta"] == 1 for c in changes)
        broken = sum(c["delta"] == -1 for c in changes)
        net = rescued - broken
        accept = sum(c["delta"] for c in effect(page, {i: a["pred"]}))
        rows.append((edits, rescued, broken, net, net * edits, accept))
    return rows


def trajectory(page):
    contributions = values(page)
    n = len(contributions)
    ranks = dict(page["order"])
    ranks["oracle"] = sorted(range(n), key=lambda i: -contributions[i][3])
    aggregate = {}
    for name, order in ranks.items():
        cumulative = [(0,) * len(METRICS)]
        for i in order:
            cumulative.append(
                tuple(
                    a + b for a, b in zip(cumulative[-1], contributions[i], strict=True)
                )
            )
        aggregate[name] = cumulative
    totals = aggregate["margin"][-1]
    aggregate["random"] = [tuple(t * k / n for t in totals) for k in range(n + 1)]
    return aggregate


def contrast(deltas):
    """Paired percentile bootstrap, resampling entire writers."""
    rng = Random(177)
    n = len(deltas)
    totals = sorted(sum(rng.choices(deltas, k=n)) for _ in range(10000))
    return dict(
        mean=sum(deltas) / n,
        low=totals[249] / n,
        high=totals[9749] / n,
        wins=sum(d > 0 for d in deltas),
        ties=deltas.count(0),
        losses=sum(d < 0 for d in deltas),
    )


def summarize(pages, *, policies=POLICIES, primary=("learned", "margin")):
    n = len(pages[0]["first"])
    writers = []
    curves = [trajectory(p) for p in pages]
    for page, curve in zip(pages, curves, strict=True):
        for policy in policies:
            writers.append(
                dict(
                    writer=page["writer"],
                    site=page["site"],
                    policy=policy,
                    **dict(zip(METRICS, curve[policy][BUDGET], strict=True)),
                )
            )
    table = []
    for policy in policies:
        for k in range(n + 1):
            if policy == "random":
                # The common denominator is the page length. Sum integer counts
                # before dividing to avoid version-dependent floating-point sums.
                totals = [
                    sum(c["margin"][n][j] for c in curves) * k / n
                    for j in range(len(METRICS))
                ]
            else:
                totals = [
                    sum(c[policy][k][j] for c in curves) for j in range(len(METRICS))
                ]
            table.append(
                dict(policy=policy, budget=k, **dict(zip(METRICS, totals, strict=True)))
            )
    diffs = [c[primary[0]][BUDGET][3] - c[primary[1]][BUDGET][3] for c in curves]
    summary = dict(
        writers=len(pages),
        budget=BUDGET,
        letters_per_session=n * len(pages),
        correct={
            k: sum(a["pred"] == a["truth"] for page in pages for a in page[k])
            for k in ("first", "second")
        },
        **{"paired_" + primary[0] + "_minus_" + primary[1]: contrast(diffs)},
        at_budget=[row for row in table if row["budget"] == BUDGET],
    )
    return writers, table, summary
