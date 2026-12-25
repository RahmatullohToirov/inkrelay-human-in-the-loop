"""Review a batch from the terminal, pause and resume, or replay the web desk."""

import argparse
import json
from pathlib import Path
import sqlite3

from inkrelay import Conflict, Journal, Review, Task
from .build import recorded
from .digit_review import import_digits, report_digits
from .corpus import ALPHABET, EXTRA
from .shift import records, RANKS
from .evaluate import effect, BUDGET


def find(writer, extended=False):
    for page in records() if extended else recorded():
        if page["writer"] == writer:
            return page
    raise ValueError("Unknown test writer")


def plan(page, policy, budget, extended=False):
    if not isinstance(policy, str) or policy not in page["order"]:
        raise ValueError("Invalid ranking policy")
    order = page["order"][policy]
    tasks = tuple(Task(str(i), page["first"][i]["pred"]) for i in order)
    prefix = "transfer/" if extended else ""
    return Review(
        tasks,
        tuple(EXTRA if extended else ALPHABET),
        budget,
        prefix + page["writer"] + "/" + policy,
    )


def replay(data, journal):
    if isinstance(data, dict) and data.get("schema") == "inkrelay/3":
        return import_digits(data, journal)
    if not isinstance(data, dict) or data.get("schema") not in (
        "inkrelay/1",
        "inkrelay/2",
    ):
        raise ValueError("Expected an Inkrelay decision export")
    extended = data["schema"] == "inkrelay/2"
    if not extended and data.get("task", "letters") != "letters":
        raise ValueError("Unknown letter study")
    if extended and (
        data.get("task") != "transfer"
        or data.get("budget") != BUDGET
        or data.get("policy") not in RANKS
    ):
        raise ValueError("Unknown transfer study or budget")
    page = find(data.get("writer"), extended)
    spec = plan(page, data.get("policy"), data.get("budget"), extended)
    answers = data.get("answers")
    if not isinstance(answers, list) or len(answers) != spec.budget:
        raise ValueError("Incomplete review")
    width = 3 if extended else 2
    for task, pair in zip(spec.selected, answers, strict=True):
        if (
            not isinstance(pair, list)
            or len(pair) != width
            or type(pair[0]) is not int
            or str(pair[0]) != task.key
        ):
            raise ValueError("Review does not match the selected tasks")
    return journal.restore(
        spec, ((str(pair[0]), pair[j]) for j in range(1, width) for pair in answers)
    )


def compare_readings(page, first, final):
    same = helped = harmed = other = 0
    for i, label in first.items():
        truth = page["first"][i]["truth"]
        if label == final[i]:
            same += 1
        elif final[i] == truth:
            helped += 1
        elif label == truth:
            harmed += 1
        else:
            other += 1
    return dict(
        unchanged=same,
        gained=helped,
        lost=harmed,
        other_change=other,
        initial_matches=sum(
            page["first"][i]["truth"] == label for i, label in first.items()
        ),
        initial_page_two_gain=sum(change["delta"] for change in effect(page, first)),
    )


def checked_page(spec, *, extended=False):
    """A matching batch name alone cannot establish the queue or proposals."""
    parts = spec.name.split("/")
    if extended and parts[0] == "transfer":
        parts = parts[1:]
    if len(parts) != 2:
        raise ValueError("Expected a study journal")
    writer, policy = parts
    page = find(writer, extended)
    if extended and (policy not in RANKS or spec.budget != BUDGET):
        raise ValueError("Invalid two-pass study")
    if spec != plan(page, policy, spec.budget, extended):
        raise Conflict("Journal does not match the study queue")
    return page


def check_passes(state, events):
    keys = [t.key for t in state.plan.selected]
    if state.version != 2 * BUDGET + 1 or list(state.answers) != keys:
        raise Conflict("Expected two complete review passes")
    if events is not None:
        if [e.get("key") for e in events[1:-1]] != keys * 2 or any(
            e["label"] != state.answers[e["key"]] for e in events[1 + BUDGET : -1]
        ):
            raise Conflict("Unexpected two-pass review order")


def score(state, events=None):
    if state.plan.name.startswith("digits/"):
        return report_digits(state)
    state.result()
    extended = state.plan.name.startswith("transfer/")
    page = checked_page(state.plan, extended=extended)
    if extended:
        check_passes(state, events)
    answers = {int(i): v for i, v in state.answers.items()}
    changes = effect(page, answers)
    correct = sum(r["pred"] == r["truth"] for r in page["second"])
    result = dict(
        batch=state.plan.name,
        reviewed=len(answers),
        abstained=sum(v is None for v in answers.values()),
        matched=sum(page["first"][i]["truth"] == v for i, v in answers.items()),
        before=correct,
        after=correct + sum(r["delta"] for r in changes),
        changes=changes,
    )
    if extended and events is not None:
        initial = {int(e["key"]): e["label"] for e in events[1 : 1 + BUDGET]}
        result["revision"] = compare_readings(page, initial, answers)
    return result


def preview(ink):
    dots = set()
    for stroke in ink:
        for (x, y), (a, b) in zip(stroke, stroke[1:] + stroke[-1:]):
            n = max(abs(x - a), abs(y - b), 1)
            for t in range(n + 1):
                dots.add(((x + (a - x) * t // n) // 3, (y + (b - y) * t // n) // 6))
    xs, ys = zip(*dots)
    for y in range(min(ys), max(ys) + 1):
        print(
            "".join("#" if (x, y) in dots else " " for x in range(min(xs), max(xs) + 1))
        )


def show(state, journal):
    if state.sealed:
        print(json.dumps(score(state, journal.events()), indent=2))
        return
    page = checked_page(state.plan)
    print(
        f"{state.plan.name}   revision {state.version}   pending {len(state.pending)}"
    )
    if not state.pending:
        print(f"Ready to seal at revision {state.version}")
        return
    item = state.pending[0]
    preview(page["first"][int(item.key)]["ink"])
    print(f"Item {item.key}   suggested {item.prediction}")
    print(f"Use decide <database> {state.version} {item.key} <letter or ->")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for key in ("start", "show", "decide", "seal", "events", "replay"):
        cmd = commands.add_parser(key)
        cmd.add_argument("database", type=Path)
        if key == "start":
            cmd.add_argument("--writer", default="W14")
            cmd.add_argument("--policy", default="learned")
            cmd.add_argument("--budget", type=int, default=8)
        if key in ("decide", "seal"):
            cmd.add_argument("version", type=int)
        if key == "decide":
            cmd.add_argument("item")
            cmd.add_argument(
                "label", help="A single case-sensitive letter, or - to abstain"
            )
        if key == "replay":
            cmd.add_argument("export", type=Path)
    args = parser.parse_args()
    journal = Journal(args.database)
    try:
        if args.command in ("decide", "seal"):
            # Only interactive letter studies are editable through this CLI.
            checked_page(journal.read().plan)
        match args.command:
            case "start":
                state = journal.create(
                    plan(find(args.writer), args.policy, args.budget)
                )
            case "show":
                state = journal.read()
            case "decide":
                state = journal.decide(
                    args.version, args.item, None if args.label == "-" else args.label
                )
            case "seal":
                state = journal.seal(args.version)
            case "events":
                print(json.dumps(journal.events(), indent=2))
                return
            case "replay":
                state = replay(json.loads(args.export.read_bytes()), journal)
        show(state, journal)
    except (ValueError, OSError, sqlite3.Error, Conflict) as exc:
        parser.exit(1, f"Review failed: {exc}\n")


if __name__ == "__main__":
    main()
