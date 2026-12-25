# Inkrelay

**Can a reviewer teach an agent something by saying “yes”?**

When writer W14 wrote a lowercase `g`, the agent read it correctly. On the next page, the same writer’s `g` looked like a `y` to the agent. Keeping the first confirmation fixed the second reading. A system that saves only corrections misses that opportunity.

[**Review eight letters**](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/#desk/W14/learned) · [Compare review policies](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/#study) · [Use the Python API](GUIDE.md) · [Protocol](METHODS.md) · [Data card](data/README.md)

[![Inkrelay handwriting desk. A handwritten letter, a queue of eight samples and the agent’s proposal.](docs/preview.png)](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/)

Inkrelay is a small Python framework for classification agents that pause for a limited number of human decisions. It includes a handwriting study and an offline review desk. Rank proposals, ask a reviewer to confirm, edit or abstain, then inspect where those decisions change later predictions.

## Nine fixes came from confirmations

Twenty held-out writers each supplied two sets of 52 letters. A frozen nearest-neighbor classifier read **634 of 1,040** second-page letters correctly. The learned policy requested eight reviews per writer. With the dataset labels as ideal responses, it raised that count to **667**. Saving edits alone reached **658**. Accepting every suggestion without checking it left the total at **634**.

| How the agent chose eight letters | Page one fixes | Page two rescues | Page two regressions | Net page two gain |
| --- | ---: | ---: | ---: | ---: |
| Predicted gain | 107 | 33 | 0 | +33 |
| Smallest margin between classes | 105 | 30 | 0 | +30 |
| Most distant from the training set | 85 | 29 | 1 | +28 |
| Uniform random, exact expectation | 55.7 | 15.7 | 1.2 | +14.5 |
| Hindsight bound for page two | 76 | 89 | 0 | +89 |

The learned policy beat uncertainty on five writers, tied on nine and lost on six. The average gap was **0.15 letters per writer** with a paired 95% bootstrap interval of **−0.40 to +0.70**. This sample gives no clear winner. The hindsight row uses future labels and is unavailable to a deployed agent.

[All 53 budgets](results/budgets.tsv) · [Per-writer outcomes](results/by-writer.tsv) · [Matching and case controls](results/controls.tsv) · [Summary](results/summary.json)

## Try it locally

Open [docs/index.html](docs/index.html) from an extracted checkout. All scripts, handwriting and fonts are local. Select a writer, replay the strokes, then confirm, replace or skip each letter. The final sheet links each changed prediction to the exact first-page example that changed it.

For a terminal review, run Python 3.11 or 3.13 from the repository root. The terminal and scoring tools use only the standard library.

```sh
git clone https://github.com/RahmatullohToirov/inkrelay-human-in-the-loop.git
cd inkrelay-human-in-the-loop
python -m study.desk start review.sqlite --writer W14 --budget 8
python -m study.desk show review.sqlite
```

Follow the printed commands to record a decision, close the terminal and resume. Or download `review.json` from the browser and replay it against the frozen predictions using a fresh database.

```sh
python -m study.desk replay imported.sqlite review.json
python -m study.desk events imported.sqlite
```

The browser stores progress in the current tab where session storage is available. Decision exports contain writer IDs and chosen letters. No reviewer responses are sent to a server or included in these study results.

## How the pieces fit

```mermaid
flowchart LR
    A[Classifier] --> B[Rank page one]
    B --> C[Select eight]
    C --> D{Reviewer}
    D -->|Confirm or edit| E[Reviewed labels]
    D -->|Abstain| F[No example]
    E --> G[Seal batch]
    F --> G
    G --> H[Compare page two matches]
    A --> I[Frozen page two prediction]
    I --> H
    H --> J[Trace each change]
```

The [Python package](inkrelay/) accepts your classifier through a callback. A SQLite journal stores the ranked batch and each revision. A stale write fails, an exact retry is safe, and the agent cannot use an unfinished batch through its transfer API. [Run a minimal example](GUIDE.md#use-another-classifier).

## Reproduce the study

```sh
python -S -m study.build --score-only
python -m pip install -r requirements-study.txt
python -m unittest discover -s tests
python -W error -m study.build
```

The first command recomputes outcomes from recorded predictions. The last verifies the original archive, processes 6,240 letters, trains the policy from 40 leave-one-writer-out folds and compares every generated table, prediction and browser data file byte for byte. Use `--output fresh/run` with a new path to retain a separate copy. [Browser tests and CI](CONTRIBUTING.md).

## Scope and next experiments

These are **simulated reviews of real pen trajectories**. The two pages are batches of isolated characters, each containing every ASCII letter once in each case. The target records the requested letter. Review difficulty, time, fatigue and anchoring are unmeasured. The classifier is deliberately simple, and results on these writers do not establish a benefit on documents or other alphabets.

A next study could compare seeing the agent’s proposal before versus after making an independent reading, with consenting reviewers, a time budget and new writers. The current desk shows the proposal first.

## Credit

Code under [MIT](LICENSE). Handwriting adapted from [UJI Pen Characters v2](https://doi.org/10.24432/C5FG8S), Prat, Castro, Llorens, Marzal and Vilar (2008), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [data transformations](data/README.md) and [font licenses](docs/fonts/). Cite the software and source dataset separately using [CITATION.cff](CITATION.cff).
