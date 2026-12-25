"""Review a batch from the terminal, pause and resume, or replay the web desk."""

import argparse
import json
from pathlib import Path
import sqlite3

from inkrelay import Conflict, Journal, Review, Task
from .build import recorded
from .corpus import ALPHABET
from .evaluate import effect


def find(writer):
    for page in recorded():
        if page["writer"] == writer:
            return page
    raise ValueError("Unknown test writer")


def plan(page, policy, budget):
    if not isinstance(policy, str) or policy not in page["order"]:
        raise ValueError("Invalid ranking policy")
    order = page["order"][policy]
    tasks = tuple(Task(str(i), page["first"][i]["pred"]) for i in order)
    return Review(tasks, tuple(ALPHABET), budget, page["writer"] + "/" + policy)


def replay(data, journal):
    if not isinstance(data, dict) or data.get("schema") != "inkrelay/1":
        raise ValueError("Expected inkrelay/1 export")
    page = find(data.get("writer"))
    spec = plan(page, data.get("policy"), data.get("budget"))
    answers = data.get("answers")
    if not isinstance(answers, list) or len(answers) != spec.budget:
        raise ValueError("Incomplete review")
    for task, pair in zip(spec.selected, answers, strict=True):
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or type(pair[0]) is not int
            or str(pair[0]) != task.key
            or (pair[1] is not None and pair[1] not in spec.labels)
        ):
            raise ValueError("Review does not match the selected tasks")
    state = journal.create(spec)
    for i, label in answers:
        state = journal.decide(state.version, str(i), label)
    return journal.seal(state.version)


def score(state):
    state.result()
    page = find(state.plan.name.split("/")[0])
    answers = {int(i): v for i, v in state.answers.items()}
    changes = effect(page, answers)
    correct = sum(r["pred"] == r["truth"] for r in page["second"])
    return dict(
        batch=state.plan.name,
        reviewed=len(answers),
        abstained=sum(v is None for v in answers.values()),
        matched=sum(page["first"][i]["truth"] == v for i, v in answers.items()),
        before=correct,
        after=correct + sum(r["delta"] for r in changes),
        changes=changes,
    )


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


def show(state):
    if state.sealed:
        print(json.dumps(score(state), indent=2))
        return
    print(
        f"{state.plan.name}   revision {state.version}   pending {len(state.pending)}"
    )
    if not state.pending:
        print(f"Ready to seal at revision {state.version}")
        return
    item = state.pending[0]
    page = find(state.plan.name.split("/")[0])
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
        show(state)
    except (ValueError, OSError, sqlite3.Error, Conflict) as exc:
        parser.exit(1, f"Review failed: {exc}\n")


if __name__ == "__main__":
    main()
