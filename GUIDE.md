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

The original letter desk keeps an editable draft per writer and policy. Its JSON export stores final decisions in queue order. Replaying creates a new sealed journal with those final decisions. Intermediate browser corrections are absent. To preserve a full revision history, use the Python API or CLI throughout.

## Replay a two-pass review

Open [the two-pass desk](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#read/W14/transferred) and choose one of the 45 symbols or abstain for each prompt. Reveal the suggestions, make a second pass and download `two-pass.json`. From the source checkout, run the following commands with a new database path.

```sh
python -m study.desk replay two.sqlite two-pass.json
python -m study.desk show two.sqlite
python -m study.desk events two.sqlite
```

`inkrelay/2` uses task `transfer` and eight rows of `[page_one_index, first_reading, final_reading]` in selection order. An abstention is JSON `null`. Python validates the writer, policy, exact queue and labels before import. It records eight initial answers followed by eight final decisions and a seal. The review screen lets you step back within a pass. The export contains the committed answer for each pass. It excludes intermediate clicks.

The result includes the original and final page-two counts in `before` and `after`. Add `revision.initial_page_two_gain` to `before` for the first-pass count. The `gained` and `lost` fields count first-page matches gained or lost between passes. An abstention does not match the reference. The two scores describe decisions in this exercise. They cannot measure the causal effect of showing hints.

## Restore decisions atomically

`journal.restore(plan, decisions)` takes a new `Review` and an ordered iterable of `(key, label)` pairs. Every selected key must occur at least once. Repeated keys record revisions. The method validates the stream and commits the plan, decisions and seal together in SQLite. A failed transaction leaves no partially imported history. An existing batch raises `Conflict`. Use `journal.read()` to resume a completed import.

When loading a batch, the library checks consecutive revisions, valid actions and labels, selection membership and seal completeness. Snapshots expose a read-only mapping. These consistency checks assume a trusted local database.

## Ask one question at a time

`ActiveReview` handles a sequential nearest-neighbor classification problem. Supply one integer vector per candidate and the squared distance to the closest training example of each class, in label order. Keep vectors on a common scale. This API assumes squared Euclidean distance. It cannot directly consume arbitrary classifier probabilities.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from inkrelay import ActiveReview, Journal

pool = [("a", [1], [9, 10]), ("b", [2], [8, 10]), ("c", [20], [6, 10])]
agent = ActiveReview(["A", "B"], pool, budget=2, policy="adaptive")

first = agent.next()
assert first.key == "a"
agent.answer(first, "A")
second = agent.next()
assert second.key == "c"  # The nearby item b became less ambiguous.
agent.answer(second, "B")
assert agent.next() is None

decision = agent.predict([19], [7, 8])
assert (decision.original, decision.prediction, decision.source) == ("A", "B", "c")

with TemporaryDirectory() as folder:
    journal = Journal(Path(folder) / "review.db")
    snapshot = agent.seal(journal, name="example")
    assert snapshot.sealed and snapshot.version == 3
```

An answer of `None` spends a slot without changing the gallery. A different label edits the suggestion. `query.margin` is the relative distance gap in millionths. The default `adaptive` rule recomputes priorities. `fixed` keeps the first order and `novelty` uses the largest initial distance. `ordered` takes a complete permutation of keys in `order`. Every rule updates its suggestions using earlier decisions.

The active agent works in memory. `agent.history` returns an immutable tuple of query and answer pairs. Once all questions have been answered, `agent.plan(name="example")` returns the exact proposals and evidence that will be stored. Its `seal` method imports the completed query sequence into a fresh SQLite journal in one transaction. It records the suggestion at the moment of each review. If an application must resume before completion, keep the original inputs and the accepted key and label pairs. Recreate the agent and verify the returned key at every step. The static `Journal` workflow above persists each write as it arrives.

## Replay a digit review

Open [the digit desk](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html) or extract the offline download and open `digits.html`. You can undo a decision even after the eighth answer. This reopens the local draft. A previously exported file or sealed journal stays unchanged. After eight reviews, download `digit-review.json` and run from the source checkout with a new database name.

```sh
python -m study.desk replay digits.sqlite digit-review.json
python -m study.desk show digits.sqlite
python -m study.desk events digits.sqlite
```

The `inkrelay/3` export contains the digit task, writer group, gallery, policy, budget and ordered pairs `[sample_key, response]`. Keys and digit responses are strings. An abstention is `null`. The importer independently chooses each next sample using preceding answers. It rejects a mismatched key before writing the journal. The output includes the original and new score. Each entry in `changes` compares the final prediction with its original label and gives the closest reviewed example. Each entry in `steps` gives the query key, suggestion, answer, changes since the previous step, fixes, losses and running correct count. An abstention leaves that count unchanged. A changed answer can leave the next query unchanged. This consistency check cannot prove who made a decision.

To inspect the distinction, [open the D06 example](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#example/D06/uji/adaptive/2). Switch between **At this step** and **At the end**, then select step three. The example uses simulated reference answers. It leaves practice drafts untouched and has no decision export.

The study CLI verifies the ranked letter queue before accepting a decision or seal. Use the package API for custom batches. When displaying an imported study it checks both transfer passes in order or reconstructs the digit proposals, including each rival and margin. The checks assume a trusted local journal and checkout.
