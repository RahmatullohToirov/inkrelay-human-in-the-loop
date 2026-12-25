"""Frozen letter ranking versus a refit for the disjoint 45-character task."""

import json
from .formats import compact, tsv
from .corpus import EXTRA, FAMILIES, parse
from .recordings import predictions, load, model_text, verify
from .noise import sweep
from .evaluate import BUDGET, METRICS, summarize, values

RANKS = ("transferred", "refitted", "margin", "novelty")
FOLDER = "results/transfer"


def frozen():
    return json.loads(load("results/model.json"))


def fit_and_rank(original):
    from .model import run, priorities

    # Apply the original v0.1.0 policy, even on a clean build from raw data.
    verify("results/model.json", model_text(original).encode("utf-8"))
    model, pages = run(parse(alphabet=EXTRA), size=len(EXTRA))
    for p in pages:
        order = p["order"]
        order["refitted"] = order.pop("learned")
        for row in p["first"]:
            row["refitted"] = row.pop("benefit")
        order["transferred"] = priorities(p["first"], original)["learned"]
        for row in p["first"]:
            row["transferred"] = row.pop("benefit")
    return model, pages


def families(pages):
    totals = {
        (policy, family): [0] * (1 + len(METRICS))
        for policy in RANKS
        for family in FAMILIES
    }
    for page in pages:
        contributions = values(page)
        for policy in RANKS:
            for i in page["order"][policy][:BUDGET]:
                label = page["first"][i]["truth"]
                group = next(f for f, chars in FAMILIES.items() if label in chars)
                counts = totals[policy, group]
                counts[0] += 1
                for j, value in enumerate(contributions[i], 1):
                    counts[j] += value
    return [
        dict(
            policy=name,
            family=group,
            selected=counts[0],
            **dict(zip(METRICS, counts[1:], strict=True)),
        )
        for (name, group), counts in totals.items()
    ]


def records():
    return predictions(FOLDER)


def shift_outputs(model, pages):
    writers, curves, summary = summarize(
        pages, policies=(*RANKS, "random"), primary=RANKS[:2]
    )
    breakdown = families(pages)
    noise = sweep(pages, RANKS)
    yield FOLDER + "/unchecked.tsv", tsv(noise)
    yield FOLDER + "/model.json", model_text(model)
    yield FOLDER + "/summary.json", json.dumps(summary, indent=2) + "\n"
    yield FOLDER + "/predictions.jsonl", "".join(compact(p) + "\n" for p in pages)
    yield FOLDER + "/by-writer.tsv", tsv(writers)
    yield FOLDER + "/budgets.tsv", tsv(curves)
    yield FOLDER + "/families.tsv", tsv(breakdown)
    payload = dict(
        noise=noise,
        groups=FAMILIES,
        pages=pages,
        summary=summary,
        curves=curves,
        families=breakdown,
    )
    yield "docs/transfer-data.js", "const shift = " + compact(payload) + ";\n"
