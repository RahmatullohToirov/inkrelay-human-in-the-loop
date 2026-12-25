"""Simulate review streams and account for individual changed targets."""

from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
from string import digits
from inkrelay import ActiveReview
from inkrelay.active import squared
from .recordings import predictions
from .pen import POOL, GALLERIES
from .evaluate import BUDGET, contrast
from .formats import compact, tsv

POLICIES = ("adaptive", "fixed", "novelty")
TRIALS = 32
FOLDER = "results/digits"


def recorded_digits():
    return predictions(FOLDER)


def session(pool, gallery, policy, budget=BUDGET, order=None):
    items = [(str(r["sample"]), r["x"], r[gallery]) for r in pool]
    return ActiveReview(digits, items, budget=budget, policy=policy, order=order)


def predict(row, gallery):
    ds = row[gallery]
    return str(ds.index(min(ds)))


def change(target, source, before, after):
    truth = target["truth"]
    return dict(
        target=target["sample"],
        source=source,
        before=before,
        after=after,
        truth=truth,
        delta=(after == truth) - (before == truth),
    )


def results_for(page, gallery, history):
    """Separate immediate transitions from final changes relative to the gallery."""
    pool = {str(a["sample"]): a for a in page["pool"]}
    steps = [
        dict(step=i, key=q.key, prediction=q.prediction, answer=label, changes=[])
        for i, (q, label) in enumerate(history, 1)
    ]
    results = []
    before = after = 0
    for target in page["targets"]:
        initial = label = predict(target, gallery)
        d = min(target[gallery])
        source = None
        for step in steps:
            answer = step["answer"]
            if answer is None:
                continue
            dist = squared(pool[step["key"]]["x"], target["x"])
            if dist < d:
                source, d = step["key"], dist
                if label != answer:
                    step["changes"].append(change(target, source, label, answer))
                    label = answer
        before += initial == target["truth"]
        after += label == target["truth"]
        if initial != label:
            results.append(change(target, source, initial, label))
    running = before
    for step in steps:
        fixes = sum(c["delta"] == 1 for c in step["changes"])
        losses = sum(c["delta"] == -1 for c in step["changes"])
        running += fixes - losses
        step.update(fixes=fixes, losses=losses, after=running)
    return dict(
        writer=page["writer"],
        gallery=gallery,
        before=before,
        after=after,
        targets=len(page["targets"]),
        changes=results,
        steps=steps,
    )


def step_rows(page, gallery, policy, mode, history):
    """One row per review, including those that caused no changes."""
    report = results_for(page, gallery, history)
    for step in report["steps"]:
        yield dict(
            writer=page["writer"],
            gallery=gallery,
            policy=policy,
            feedback=mode,
            step=step["step"],
            key=step["key"],
            prediction=step["prediction"],
            answer=step["answer"],
            changed=len(step["changes"]),
            fixes=step["fixes"],
            losses=step["losses"],
            correct=step["after"],
        )


def ranked(pool, gallery, policy, unchecked=False, seed=None):
    if seed is not None:
        # Fixed permutation independent of labels and gallery.
        keys = [str(a["sample"]) for a in pool]
        order = sorted(keys, key=lambda k: sha256(f"ink-{seed}-{k}".encode()).digest())
        if not unchecked:
            return [(k, None) for k in order]
        agent = session(pool, gallery, "ordered", POOL, order)
    else:
        agent = session(pool, gallery, policy, POOL)
    truth = {str(a["sample"]): a["truth"] for a in pool}
    while (q := agent.next()) is not None:
        agent.answer(q, q.prediction if unchecked else truth[q.key])
    return [(q.key, q) for q, _ in agent.history]


def curve(order, labels, initial, goals, edges, unchecked):
    """Incremental scoring with only candidates strictly closer than the base."""
    current = initial.copy()
    best = {}
    rescued = broken = 0
    yield (0, 0)
    for key, q in order:
        label = q.prediction if unchecked else labels[key]
        for j, d in edges[key]:
            if j in best and d >= best[j]:
                continue
            best[j] = d
            delta = (label == goals[j]) - (current[j] == goals[j])
            if initial[j] == goals[j]:
                broken -= delta
            else:
                rescued += delta
            current[j] = label
        yield (rescued, broken)


def simulate(pages):
    writers = []
    orders = []
    steps = []
    totals = defaultdict(lambda: [0, 0])
    summary = {}
    for gallery in GALLERIES:
        base = 0
        paired = []
        overlaps = []
        for p in pages:
            w = p["writer"]
            a, b = p["pool"], p["targets"]
            initial = [predict(row, gallery) for row in b]
            goals = [row["truth"] for row in b]
            labels = {str(row["sample"]): row["truth"] for row in a}
            n = sum(x == y for x, y in zip(initial, goals, strict=True))
            base += n
            edges = defaultdict(list)
            for source in a:
                for j, target in enumerate(b):
                    distance = squared(source["x"], target["x"])
                    if distance < min(target[gallery]):
                        edges[str(source["sample"])].append((j, distance))
            selected = {}
            scores = {}
            for mode in ("reference", "unchecked"):
                for policy in (*POLICIES, "random"):
                    size = TRIALS if policy == "random" else 1
                    wins = losses = 0
                    for trial in range(size):
                        order = ranked(
                            a,
                            gallery,
                            policy,
                            mode == "unchecked",
                            trial if policy == "random" else None,
                        )
                        if policy != "random":
                            history = [
                                (
                                    q,
                                    labels[key]
                                    if mode == "reference"
                                    else q.prediction,
                                )
                                for key, q in order[:BUDGET]
                            ]
                            steps.extend(step_rows(p, gallery, policy, mode, history))
                            orders.append(
                                dict(
                                    writer=w,
                                    gallery=gallery,
                                    policy=policy,
                                    feedback=mode,
                                    queries=[asdict(q) for _, q in order[:BUDGET]],
                                )
                            )
                        if mode == "reference":
                            selected[policy] = {key for key, _ in order[:BUDGET]}
                        for k, (r, lost) in enumerate(
                            curve(
                                order,
                                labels,
                                initial,
                                goals,
                                edges,
                                mode == "unchecked",
                            )
                        ):
                            total = totals[gallery, policy, mode, k]
                            total[0] += r
                            total[1] += lost
                            if k == BUDGET:
                                wins += r
                                losses += lost
                    writers.append(
                        dict(
                            writer=w,
                            targets=len(b),
                            baseline=n,
                            gallery=gallery,
                            policy=policy,
                            feedback=mode,
                            rescued=wins / size,
                            broken=losses / size,
                            net=(wins - losses) / size,
                        )
                    )
                    if mode == "reference":
                        scores[policy] = wins - losses
            paired.append(scores["adaptive"] - scores["fixed"])
            overlaps.append(len(selected["adaptive"] & selected["fixed"]))
        summary[gallery] = dict(
            baseline=base,
            targets=sum(len(p["targets"]) for p in pages),
            paired=contrast(paired),
            different_sets=sum(n < BUDGET for n in overlaps),
            shared=sum(overlaps),
        )
    budgets = []
    for (gallery, policy, feedback, k), (r, lost) in totals.items():
        size = TRIALS if policy == "random" else 1
        budgets.append(
            dict(
                gallery=gallery,
                policy=policy,
                feedback=feedback,
                budget=k,
                rescued=r / size,
                broken=lost / size,
                net=(r - lost) / size,
            )
        )
    return summary, writers, budgets, orders, steps


def pool_check(pages):
    """Change which writing examples can be reviewed, keeping the gallery fixed."""
    for start in range(0, 250, 50):
        for gallery in GALLERIES:
            gains = defaultdict(int)
            diffs = []
            before = 0
            for p in pages:
                all_rows = p["pool"] + p["targets"]
                rotated = all_rows[start:] + all_rows[:start]
                pool = rotated[:POOL]
                copy = dict(writer=p["writer"], pool=pool, targets=rotated[POOL:])
                truth = {str(a["sample"]): a["truth"] for a in pool}
                local = {}
                for policy in ("adaptive", "fixed"):
                    agent = session(pool, gallery, policy)
                    while (query := agent.next()) is not None:
                        agent.answer(query, truth[query.key])
                    score = results_for(copy, gallery, agent.history)
                    local[policy] = score["after"] - score["before"]
                    gains[policy] += local[policy]
                    if policy == "adaptive":
                        before += score["before"]
                diffs.append(local["adaptive"] - local["fixed"])
            yield dict(
                offset=start,
                gallery=gallery,
                baseline=before,
                **gains,
                difference=sum(diffs),
                wins=sum(d > 0 for d in diffs),
                ties=diffs.count(0),
                losses=sum(d < 0 for d in diffs),
            )


def outputs(pages):
    summary, writers, budgets, orders, steps = simulate(pages)
    checks = list(pool_check(pages))
    yield FOLDER + "/steps.tsv", tsv(steps)
    yield FOLDER + "/pools.tsv", tsv(checks)
    yield FOLDER + "/summary.json", json.dumps(summary, indent=2) + "\n"
    yield FOLDER + "/by-writer.tsv", tsv(writers)
    yield FOLDER + "/budgets.tsv", tsv(budgets)
    yield FOLDER + "/queries.jsonl", "".join(compact(row) + "\n" for row in orders)
    yield FOLDER + "/predictions.jsonl", "".join(compact(p) + "\n" for p in pages)
    yield (
        "docs/digits-data.js",
        "const penData = "
        + compact(dict(pages=pages, budgets=budgets, summary=summary, checks=checks))
        + ";\n",
    )
