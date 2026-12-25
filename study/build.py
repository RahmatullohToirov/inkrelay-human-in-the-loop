"""Retrain and reproduce all published records, or check them in place."""

import argparse
import csv
from io import StringIO
import json
from pathlib import Path
from .corpus import ROOT, parse
from .evaluate import summarize
from .sensitivity import controls


def compact(data):
    return json.dumps(data, separators=(",", ":"), allow_nan=False)


def tsv(rows):
    f = StringIO()
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()


def outputs(model, pages):
    writers, curves, summary = summarize(pages)
    yield "results/model.json", json.dumps(model, indent=2) + "\n"
    yield "results/summary.json", json.dumps(summary, indent=2) + "\n"
    yield "results/by-writer.tsv", tsv(writers)
    yield "results/controls.tsv", tsv(controls(pages))
    yield "results/budgets.tsv", tsv(curves)
    yield "results/predictions.jsonl", "".join(compact(p) + "\n" for p in pages)
    yield "docs/pages.js", "const pages = " + compact(pages) + ";\n"
    yield "docs/curves.js", "const curves = " + compact(curves) + ";\n"


def recorded():
    return [
        json.loads(line)
        for line in (ROOT / "results/predictions.jsonl").read_bytes().splitlines()
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write results to a new directory")
    parser.add_argument(
        "--score-only",
        action="store_true",
        help="Use recorded predictions and skip model fitting",
    )
    args = parser.parse_args()
    if args.score_only:
        model = json.loads((ROOT / "results/model.json").read_bytes())
        pages = recorded()
    else:
        from .model import run

        model, pages = run(parse())
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    for name, text in outputs(model, pages):
        raw = text.encode("utf-8")
        dest = (args.output or ROOT) / name
        if args.output:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        elif dest.read_bytes() != raw:
            raise SystemExit("Mismatch in " + name)
        print(("Wrote " if args.output else "Matched ") + name)


if __name__ == "__main__":
    main()
