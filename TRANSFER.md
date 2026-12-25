# Does a review policy transfer to different characters?

## Design before evaluation

The first study used 52 letters from UJI Pen Characters v2. Set aside its fitted review model, including means and scales. Use the remaining **45 character classes** as a single new recognition task. They include 10 digits, 14 accented letters and 21 other marks. No stroke appears in both tasks. The same 60 writers participated in both, so this tests a change of characters within one collection.

Build the nearest-neighbor gallery for the 45 classes from both sessions of the original 40 training writers. This experiment transfers the **review ranking**. The recognizer needs labeled examples of the new characters. It does not recognize unseen classes without examples.

For each of the 20 evaluation writers, rank session 01 before using any answers or any session 02 inputs. Retain the original two-view representation, transfer rule, case sensitivity, session order, score rounding, stable ties and eight reviews per writer. Compare these five ways of selecting reviews.

- **Transferred** uses the unchanged letter ranker.
- **Refitted** estimates the same ridge model using only the 45 new classes in 40 leave-one-training-writer-out folds. Freeze the feature set and penalty.
- **Uncertainty** prioritizes the smallest relative margin.
- **Novelty** prioritizes the greatest distance from the reference gallery.
- **Random** reports the exact uniform expectation.

The primary comparison is transferred minus refitted net additional correct session 02 characters per writer, paired at eight reviews. Use the original paired writer bootstrap procedure. Report the point estimate, interval and writer wins, ties and losses. This is exploratory. The original test writers have already appeared in the letter study.

For each queue, distinguish first-page corrections, second-page rescues and regressions. Recalculate the second-page gain when storing edits alone. Give the full budget curves and inspect which character families receive reviews. The family of a reviewed sample comes from its page-one reference label and is used only for analysis. No observations from the interactive desk enter the benchmark.

## Results

The new gallery contains 3,600 labeled training samples. Each training fold uses 3,510 samples from 39 writers, leaving one writer out for both sessions. The refitted policy uses 1,800 training rows. The [frozen model](results/model.json) is checked against the SHA-256 digest of the original release. The 20 test writers contribute 900 characters per session. The recognizer initially got 671 first-page and 661 second-page characters right.

| Eight reviews per writer | Page one fixes | Page two rescues | Regressions | Net gain | Edits alone |
| --- | ---: | ---: | ---: | ---: | ---: |
| Transferred | 100 | 26 | 1 | +25 | +18 |
| Refitted | 118 | 25 | 2 | +23 | +17 |
| Uncertainty | 96 | 18 | 1 | +17 | +11 |
| Novelty | 71 | 22 | 2 | +20 | +15 |
| Uniform expectation | 40.71 | 14.93 | 1.07 | +13.87 | +8.18 |

Refitting corrected 18 more errors immediately, yet the later advantage was unclear. Transferred minus refitted was +0.10 correct characters per writer (paired 95% percentile interval −0.35 to +0.55, 10,000 writer resamples). The transferred policy won six comparisons, tied nine and lost five. The two policies need not be equivalent. The interval supports differences in either direction.

The transferred policy selected 92 accented letters, 46 digits and 22 other marks. Accented letters accounted for 16 of the 25 net gains. These counts combine the number selected and the gains per selected character. They do not measure the relative difficulty of the three groups.

[Writer comparisons](results/transfer/by-writer.tsv) · [Selection by family](results/transfer/families.tsv) · [All budgets from 0 to 45](results/transfer/budgets.tsv) · [Input predictions](results/transfer/predictions.jsonl) · [Refitted model](results/transfer/model.json)

### When correct feedback hurts

[Toggle W33’s review](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#trace/transferred/all/W33/37). The first-page item at position 19 is a correctly identified zero. On page two, the model initially recognizes position 37 as `Ü`. The distance to the closest training example is 152,133. The reviewed zero is slightly closer at 150,622. The strict nearest-neighbor rule transfers the wrong label. This is the sole regression among the transferred policy’s 160 ideal reviews at budget eight.

[Compare W14’s result](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#trace/transferred/all/W14/10). A confirmation of `Ñ` fixes a subsequent `Á` prediction. Both examples were chosen after looking at the results to illustrate the mechanism. Browser positions count from one. JSON positions count from zero.

## What happens if suggestions go unchecked?

This additional sensitivity analysis followed the first evaluation. At a fixed budget of eight, each review independently either accepts the suggestion with probability p or supplies the reference with probability 1 − p. One decision applies to every target it owns. The probability is hypothetical and independent of the character and writer. Actual people may make correlated mistakes, abstain, or use a third label.

For each writer and policy start with all mass on zero. For an item with reference gain g and unchecked gain u, send (1 − p) of the mass at x to x + g and p to x + u. Merge equal totals. After eight items, sum the probabilities below zero to obtain the probability of harming that writer. Summing across writers gives the expected count of writers worse off relative to the frozen recognizer. The implementation carries integer mass with denominator 100⁸ until reporting. The [test](tests/test_transfer.py) checks every one of 256 response patterns in each of 80 queues at p = 0.25, using joint page predictions.

| Unchecked probability | Expected net gain, transferred | Expected writers worse off, out of 20 |
|---|---:|---:|
| 0% | +25.00 | 1.00 |
| 25% | +16.75 | 2.24 |
| 50% | +8.50 | 3.69 |

Under this assumption the expected total is `25 − 33p`. It reaches zero at about 76% unchecked. That crossing is specific to these recorded decisions. It is not a human performance threshold. [Explore the rates](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#results) or download [all 84 rows](results/transfer/unchecked.tsv).

## Reproduce or try a queue

Run `python -S -m study.build --score-only` for both studies using the stored predictions. Install `requirements-study.txt` and run `python -m study.build` to repeat extraction, model training and evaluation. The [original protocol](METHODS.md) defines the shared image representation, model and scoring.

The [two-pass review](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/transfer.html#read/W14/transferred) is an individual exercise. It records first readings before showing the agent’s suggestions and then asks for final readings. An abstention supplies no label. The desk compares both sets of readings with the reference and reports the two alternative page-two scores. Seeing a case elsewhere, repeating a queue or simply taking a second look can change an answer. The exercise cannot isolate the effect of suggestions. No practice responses enter the study.
