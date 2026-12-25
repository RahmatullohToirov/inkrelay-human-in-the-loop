# Human review API

## Use another classifier

Install the package with `python -m pip install .` from the repository. The core package has no runtime dependencies beyond Python 3.11 or later. The study and desk live in the source checkout.

This example wraps the output of a hypothetical two-class classifier. A larger priority means an earlier review. The example uses one uncertain label and one confident one.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from inkrelay import Agent, Journal, Match, Proposal

def classify(probability):
    label = "diagram" if probability >= 0.5 else "text"
    uncertainty = 1 - abs(2 * probability - 1)
    return Proposal(label, uncertainty, evidence=f"p(diagram)={probability}")

with TemporaryDirectory() as tmp:
    path = Path(tmp) / "batch.db"
    agent = Agent(Journal(path), ["diagram", "text"])
    state = agent.propose([("a", 0.95), ("b", 0.49)], classify, budget=1)
    assert state.pending[0].key == "b"

    # A reviewer can reopen this file in another process.
    reviewer = Journal(path)
    state = reviewer.decide(state.version, "b", "diagram")
    final = reviewer.seal(state.version)
    assert final.result() == {"a": "diagram", "b": "diagram"}

    # The caller computes the closest source and its distance advantage.
    new_items = [Match("text", "b", 0.4), Match("text", "a", 0.8)]
    assert agent.apply(new_items) == ["diagram", "text"]
```

Replace the temporary filename with a persistent, private path to resume later. The journal stores the key, proposal, evidence, rank order and decisions as plain local data. A caller that needs source images should resolve keys against its own data store. Avoid putting sensitive data in evidence. Use one database per batch.

## Decision protocol

1. Call `Agent.propose` with unique string keys, a pure prediction callback, a finite priority and a budget between zero and the number of items. Ties keep input order. Alternatively supply a pre-ranked `Review` directly to `Journal.create`.
2. Call `journal.read()` to resume the exact plan. The version starts at zero. Present the selected items to the reviewer. The budget counts distinct selected items, including abstentions. Revisions can cost additional human time.
3. Pass the displayed version and item key to `journal.decide(version, key, label)`. An unchanged label is an approval, a new valid label is an edit and `None` is an abstention. A revision supersedes a previous answer for the same key. The earlier event stays in `journal.events()`.
4. Seal with the current version when there are no pending items. An identical retry at its original version returns the latest state without another write. A conflicting write raises `Conflict`. Reload before asking a reviewer to reconcile it. A sealed plan cannot be edited through the API.
5. Read `final.result()` for the first batch. Unselected items retain their predictions. Abstentions are explicit `None` values. For a new batch, call `agent.apply` with one `Match` per item, using the original label vocabulary in the original order.

For each new item, the application supplies its predicted label, nearest original item key and the distance to the classifier’s frozen match minus the distance to that original item. A positive advantage and a reviewed label allow transfer. A tie, a missing review or an abstention keeps the original prediction. Pass `edits_only=True` to ignore approvals.

The journal serializes writers with SQLite transactions. It handles local retries within a batch. It offers no remote authentication, tamper evidence, multi-tenant isolation or transaction guarantee for a tool you call afterwards. Use a trusted local database and keep external actions separate.

## Terminal workflow

From the repository root, try a one-slot batch. W14’s first selected item is 37 under the learned policy. Item IDs are zero-based page positions.

```sh
python -m study.desk start tiny.sqlite --budget 1
python -m study.desk decide tiny.sqlite 0 37 f
python -m study.desk seal tiny.sqlite 1
python -m study.desk show tiny.sqlite
```

Use `-` as the label to abstain. Use `--policy margin` or `--policy novelty` on start to change the selection rule. The first answer takes effect only after sealing.

The web desk keeps an editable draft per writer and policy. Its JSON export stores final decisions in queue order. Replaying creates a new sealed journal with those final decisions. Intermediate browser corrections are absent. To preserve a full revision history, use the Python API or CLI throughout.
