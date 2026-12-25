# Inkrelay — Human-in-the-Loop Learning

**Should an agent change its next question after every human review?**

Inkrelay is a Python framework for reviewing classification decisions. An agent asks one question at a time, learns from confirmations and corrections, and traces each changed prediction back to the review that caused it. Three studies use **22,632 handwriting samples** from [two public collections](data/README.md).

[**Try adaptive digit review**](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html) · [Compare policies](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#results) · [Python API](GUIDE.md) · [Digit features](data/digit-paths.tsv) · [Offline downloads](https://github.com/RahmatullohToirov/inkrelay-human-in-the-loop/releases/latest)

[![The digit agent suggests 5. A reviewer can enter 9, accept the suggestion or skip the sample.](docs/digits-preview.png)](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#desk/D01/uji/adaptive)

## How much did eight reviews per group help?

A classifier trained on 800 UJI examples read **2,551 of 2,798** digits correctly on a separate collection. Each of 14 test groups received eight simulated reviews. Choosing the next question after each answer raised the total to **2,716** correct. Choosing all eight questions in advance reached **2,718**.

The two rules selected different sets for 12 groups. Their score difference was small and uncertain. Changing which samples could be reviewed reversed the ordering in four additional checks. [See all five candidate batches](DIGITS.md#candidate-batch-sensitivity).

| How the agent chose reviews | Errors fixed | Correct readings lost | Net gain |
|---|---:|---:|---:|
| Adaptive uncertainty | 166 | 1 | +165 |
| Fixed uncertainty | 168 | 1 | +167 |
| Most unfamiliar first | 131 | 1 | +130 |
| Random, mean of 32 orders | 55.91 | 1.44 | +54.47 |

These results use the reference digit as feedback. When the agent accepted every suggestion unchecked, adaptive review spoiled 54 correct readings. [Switch the feedback rule](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#results) to see both effects.

## What the final score hides

[Follow the second review in group D06](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#example/D06/uji/adaptive/2). The agent correctly identified a handwritten `2`. Confirming it made three other digits look more like twos, dropping the score from **198 to 195**. The next confirmation restored all three and fixed two more. The final score of **200** hides the temporary errors.

Choose **At this step** to see the predictions that changed immediately. Choose **At the end** to see which final changes still depend on that example. The [step table](results/digits/steps.tsv) records all 1,344 decisions across the three deterministic policies, two galleries, two feedback rules and 14 groups.

## Three studies

| Question | Samples | Explore | Evidence |
| --- | ---: | --- | --- |
| Does the queue need to change after every answer? | 10,992 Pen Digits samples | [Adaptive desk](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html) | [Digit study](DIGITS.md) |
| Can a correct confirmation help later? | 6,240 ASCII letters | [Review desk](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/) | [Letter study](METHODS.md) |
| Does the review policy transfer to new characters? | 5,400 digits, accented letters and marks | [Transfer lab](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#results) | [Follow-up study](TRANSFER.md) |

The digit study also reuses 800 UJI training examples already counted in the transfer study. The sample total counts each source record once.

## Immediate fixes and later gains can disagree

Writer W33 drew a zero. The agent got it right, and the simulated reviewer confirmed it. On the next page, that zero was the closest match for an `Ü`. Keeping the confirmation turned a correct prediction into an error. [Toggle that review](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#trace/transferred/all/W33/37) or [read a queue before seeing hints](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#read/W14/transferred).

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

Extract the [offline desk](https://github.com/RahmatullohToirov/inkrelay-human-in-the-loop/releases/latest/download/inkrelay-desk.zip) or clone the repository. Open `digits.html` for adaptive review, `transfer.html` for two passes, or `index.html` for letters. In the repository these files are under `docs/`. All scripts, handwriting and fonts are local. Select a writer, replay the strokes, then confirm, replace or skip each letter. The final sheet links each changed prediction to the exact first-page example that changed it.

In the [two-pass exercise](docs/transfer.html), first read eight characters yourself. Then see what the agent suggested and compare your final choices. You can [replay both passes in Python](GUIDE.md#replay-a-two-pass-review).

For digit reviews, [replay the exported sequence](GUIDE.md#replay-a-digit-review) and verify every query and decision.

For a terminal letter review, run Python 3.11 or 3.13 from the repository root. The terminal and scoring tools use only the standard library.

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

The browser stores progress in the current tab where session storage is available. Decision exports contain group IDs, sample keys and the selected responses. No reviewer responses are sent to a server or included in these study results.

## How the pieces fit

```mermaid
flowchart LR
    A[Classifier] --> B[Rank candidates]
    B --> C[Request a review]
    C --> D{Reviewer}
    D -->|Confirm or edit| E[Reviewed labels]
    D -->|Abstain| F[No example]
    E --> K{Budget left?}
    F --> K
    K -->|Yes| B
    K -->|No| G[Seal batch]
    G --> H[Compare evaluation matches]
    A --> I[Frozen prediction]
    I --> H
    H --> J[Trace each change]
```

Use [ActiveReview](GUIDE.md#ask-one-question-at-a-time) for sequential nearest-neighbor decisions or [Agent](GUIDE.md#use-another-classifier) for a fixed batch from a classifier callback. A SQLite journal stores the ranked batch and each revision. A stale write fails, an exact retry is safe, and the agent cannot use an unfinished batch through its transfer API. [Run a minimal example](GUIDE.md#use-another-classifier).

## Reproduce all three studies

```sh
python -S -m study.build --score-only
python -m pip install -r requirements-study.txt
python -m unittest discover -s tests
python -W error -m study.build
```

The first command verifies checksums for both models and all three prediction files before recomputing outcomes. The last checks both sources, processes 22,632 samples and refits the review policies and digit galleries. It compares the generated tables, predictions and browser data files byte for byte. Use `--output fresh/run` with a new path to retain a separate copy. To check that no saved outputs are needed, run `python tests/from_archives.py`. It copies only Python sources and the two data archives into a temporary directory and compares all 25 regenerated files. [Browser tests and CI](CONTRIBUTING.md).

For an independent check, run `python examples/reproduce_digits.py`. This [standalone NumPy example](examples/reproduce_digits.py) reads only the portable feature table. It reconstructs both galleries, chooses the review sequences and checks the four final scores. The [digit download](https://github.com/RahmatullohToirov/inkrelay-human-in-the-loop/releases/latest/download/inkrelay-digits.zip) contains the example and data.

## Scope and next experiments

These are **simulated reviews of real pen trajectories**. The UJI studies use paired writing sessions. The Pen Digits study uses constructed batches with groups inferred from source comments. They do not represent documented time intervals. Targets record the requested characters. Review difficulty, time, fatigue and anchoring are unmeasured. The classifier is deliberately simple, and results on these writers do not establish a benefit on documents or other alphabets.

A next study could compare seeing the agent’s proposal before versus after making an independent reading, with consenting reviewers, a time budget and new writers. The current two-pass exercise always shows hints second, so it cannot distinguish the effects of suggestions and repeated viewing.

## Credit

Code under [MIT](LICENSE). Handwriting adapted from [Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K), Alpaydin and Alimoglu (1996), and [UJI Pen Characters v2](https://doi.org/10.24432/C5FG8S), Prat, Castro, Llorens, Marzal and Vilar (2008), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [data transformations](data/README.md) and [font licenses](docs/fonts/). Cite the software and source datasets separately using [CITATION.cff](CITATION.cff).
