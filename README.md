# Inkrelay

**When does confirming a correct answer cause a later mistake?**

Writer W33 drew a zero. The agent got it right, and the simulated reviewer confirmed it. On the next page, that zero was the closest match for an `Ü`. Keeping the confirmation turned a correct prediction into an error.

[**Toggle the review**](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#trace/transferred/all/W33/37) · [Try a two-pass review](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#read/W14/transferred) · [Review eight letters](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/) · [Python API](GUIDE.md) · [Downloads](https://github.com/RahmatullohToirov/inkrelay-human-in-the-loop/releases/latest)

[![Two real handwriting samples from W33. Toggle a confirmed zero to see why it changes a later Ü.](docs/transfer-preview.png)](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#trace/transferred/all/W33/37)

Inkrelay is a Python framework for classification agents that pause for human review. Rank proposals, ask a reviewer to confirm, edit or abstain, then trace each change in later predictions to the review that caused it. The library works with your classifier. The two handwriting studies use all **11,640 pen traces from 60 writers** in [UJI Pen Characters v2](data/README.md).

| Question | Samples | Explore | Evidence |
| --- | ---: | --- | --- |
| Can a correct confirmation help later? | 6,240 ASCII letters | [Review desk](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/) | [Letter study](METHODS.md) |
| Does the review policy transfer to new characters? | 5,400 digits, accented letters and marks | [Transfer lab](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#results) | [Follow-up study](TRANSFER.md) |

## Immediate fixes and later gains can disagree

On 45 new classes, a policy trained to choose reviews for ordinary letters corrected 100 errors on page one. Refitting the policy for those new classes corrected 118. On page two, the original policy gained 25 correct readings and the refitted one gained 23. That two-character gap is inconclusive, with a paired 95% interval of −0.35 to +0.55 characters per writer.

Both policies used the same recognizer trained on the new classes. Only review selection changed. The studies share writers. [Compare all 46 budgets](results/transfer/budgets.tsv) or [see what happens when suggestions go unchecked](TRANSFER.md#what-happens-if-suggestions-go-unchecked).

## Nine fixes came from confirmations

In the original study, confirming W14’s lowercase `g` fixed a later misreading as `y`. Twenty held-out writers each supplied two sets of 52 letters. A frozen nearest-neighbor classifier read **634 of 1,040** second-page letters correctly. The learned policy requested eight reviews per writer. With the dataset labels as ideal responses, it raised that count to **667**. Saving edits alone reached **658**. Accepting every suggestion without checking it left the total at **634**.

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

In the [two-pass exercise](docs/transfer.html), first read eight characters yourself. Then see what the agent suggested and compare your final choices. You can [replay both passes in Python](GUIDE.md#replay-a-two-pass-review).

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

The first command recomputes outcomes from recorded predictions. The last verifies the original archive, processes 11,640 samples, trains two policies using 40 leave-one-writer-out folds each and compares every generated table, prediction and browser data file byte for byte. Use `--output fresh/run` with a new path to retain a separate copy. [Browser tests and CI](CONTRIBUTING.md).

## Scope and next experiments

These are **simulated reviews of real pen trajectories**. The two pages are batches of isolated characters, each containing one example per class in that task. The target records the requested letter. Review difficulty, time, fatigue and anchoring are unmeasured. The classifier is deliberately simple, and results on these writers do not establish a benefit on documents or other alphabets.

A next study could compare seeing the agent’s proposal before versus after making an independent reading, with consenting reviewers, a time budget and new writers. The current two-pass exercise always shows hints second, so it cannot distinguish the effects of suggestions and repeated viewing.

## Credit

Code under [MIT](LICENSE). Handwriting adapted from [UJI Pen Characters v2](https://doi.org/10.24432/C5FG8S), Prat, Castro, Llorens, Marzal and Vilar (2008), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [data transformations](data/README.md) and [font licenses](docs/fonts/). Cite the software and source dataset separately using [CITATION.cff](CITATION.cff).
