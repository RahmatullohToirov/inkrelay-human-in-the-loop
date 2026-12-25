"""Retrain and reproduce all published records, or check them in place."""

import argparse
from itertools import chain
import json
from pathlib import Path
from .digits import outputs as digit_outputs, recorded_digits
from .pen import fit_digits, digit_paths
from .formats import compact, tsv
from .corpus import ROOT, parse
from .evaluate import summarize
from .sensitivity import controls
from .recordings import load, predictions, model_text, verify, PINS
from .shift import fit_and_rank, shift_outputs, records, FOLDER, frozen


def outputs(model, pages):
    writers, curves, summary = summarize(pages)
    yield "results/model.json", model_text(model)
    yield "results/summary.json", json.dumps(summary, indent=2) + "\n"
    yield "results/by-writer.tsv", tsv(writers)
    yield "results/controls.tsv", tsv(controls(pages))
    yield "results/budgets.tsv", tsv(curves)
    yield "results/predictions.jsonl", "".join(compact(p) + "\n" for p in pages)
    yield "docs/pages.js", "const pages = " + compact(pages) + ";\n"
    yield "docs/curves.js", "const curves = " + compact(curves) + ";\n"


def recorded():
    return predictions("results")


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
        model = frozen()
        digit_pages = recorded_digits()
        shifted = json.loads(load(FOLDER + "/model.json")), records()
        pages = recorded()
    else:
        from .model import run

        model, pages = run(parse())
        shifted = fit_and_rank(model)
        digit_pages = fit_digits()
    paths = (
        [] if args.score_only else [("data/digit-paths.tsv", tsv(list(digit_paths())))]
    )
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    for name, text in chain(
        outputs(model, pages),
        shift_outputs(*shifted),
        digit_outputs(digit_pages),
        paths,
    ):
        raw = text.encode("utf-8")
        if not args.output and name in PINS:
            verify(name, raw)
        dest = (args.output or ROOT) / name
        if args.output:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        elif dest.read_bytes() != raw:
            raise SystemExit("Mismatch in " + name)
        print(("Wrote " if args.output else "Matched ") + name)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Build failed. {exc}") from None
