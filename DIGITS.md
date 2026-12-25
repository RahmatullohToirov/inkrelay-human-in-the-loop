# Do the next questions change when an agent learns?

## Design before fitting

Use a second collection, [Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K), to evaluate a sequential review agent. Preserve the official split. Interpret the last two integer fields of each raw `.COMMENT` as a split-local writer group and sample number. The counts and ranges agree with the published design, but the names file does not explicitly define these fields. Treat the groups as inferred. Sort each test group by sample number. Use the first 50 available samples as the candidate pool and reserve the rest as targets. These are constructed batches, with no claim about elapsed time or independent sessions.

Compare two galleries using an identical 16-point, arc-length-resampled trajectory representation and squared Euclidean nearest-neighbor rule.

* **Across collections.** Use only the 800 digit traces of the 40 UJI training writers. Exclude UJI evaluation writers. No Pen Digits training labels enter this gallery.
* **Within collection.** Use all 7,494 Pen Digits training traces. The comparison changes both gallery size and source. It is descriptive.

For each gallery and test group, choose eight of 50 samples. A review returns the reference digit. Add its vector and label to the gallery for that group only. Predict the held-out targets using the augmented gallery. Retain the original match on exact distance ties. If two reviewed examples tie, prefer the earlier review.

Compare sequential uncertainty (recompute the relative nearest-class margin after each response), fixed uncertainty (freeze the initial order), fixed novelty (largest original nearest distance) and an average over 32 seeded uniform permutations. Evaluate budgets 0 through 50, separately reporting rescues and regressions. At eight reviews, also assess the effect of adding unchecked suggestions by replaying the same policies with the current prediction as the response at each step.

The primary contrast is sequential minus fixed net additional correct targets at eight reviews in the across-collection setting. Use the paired group bootstrap from the [first study](METHODS.md). Also report queue overlap and the number of groups where the selected sets differ. All other comparisons are exploratory. No labels or distances from evaluation targets enter the review scheduler. No real reviewer decisions are simulated as observations of human behavior.

## Results

At eight reference reviews for each of 14 groups, the UJI gallery went from **2,551 to 2,716 correct** on 2,798 evaluation targets with adaptive selection. The agent changed which examples it chose in 12 groups. The two policies shared 84 of 112 selected examples. The adaptive policy scored above fixed selection on one group, below on three and tied on ten. The difference was −0.14 correct digits per group, with a paired 95% percentile interval of −0.71 to +0.50.

| Selection | UJI fixes | UJI losses | UJI net | Pen Digits fixes | Pen Digits losses | Pen Digits net |
|---|---:|---:|---:|---:|---:|---:|
| Adaptive | 166 | 1 | +165 | 16 | 0 | +16 |
| Fixed | 168 | 1 | +167 | 17 | 0 | +17 |
| Novelty | 131 | 1 | +130 | 13 | 0 | +13 |
| Random mean | 55.91 | 1.44 | +54.47 | 4.75 | 0 | +4.75 |

The Pen Digits gallery got 2,747 correct before feedback. Its much smaller remaining error count limits potential rescues. With unchecked suggestions, adaptive feedback rescued eight and spoiled 20 predictions for a net change of −12. The UJI gallery had 93 rescues and 54 regressions under that same unchecked policy, so a positive total alone would hide substantial harm.

[Explore the curves](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#results) · [All budgets](results/digits/budgets.tsv) · [Per-group results](results/digits/by-writer.tsv) · [Decision traces](results/digits/queries.jsonl) · [Paired comparison](results/digits/summary.json)

## Which changes last?

The final comparison can hide a prediction that changed twice. In [D06 at the second review](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#example/D06/uji/adaptive/2), sample 36 is a correctly predicted `2`. Adding it makes targets 103, 135 and 193 switch from `1` to `2`. At step three, sample 10 is a closer match for all three. Confirming that `1` restores them and fixes two other targets. Only the two new fixes appear in the final comparison.

| Adaptive review with UJI examples | Wrong to right | Right to wrong | Net |
|---|---:|---:|---:|
| Reference labels, sum of individual steps | 170 | 5 | +165 |
| Reference labels, original to final | 166 | 1 | +165 |
| Unchecked suggestions, sum of individual steps | 102 | 63 | +39 |
| Unchecked suggestions, original to final | 93 | 54 | +39 |

The [step table](results/digits/steps.tsv) compares consecutive states, including reviews with no visible effect. Each row gives the group, gallery, policy, feedback, step number, sample key, prediction at query time, answer, number of changed labels, fixes, losses and running correct count. A change between two wrong labels counts only toward `changed`. A later review may become the closest match without changing the predicted label. The [final comparison](results/digits/by-writer.tsv) counts each target once relative to its initial prediction.

These exploratory counts use the original pool and eight reviews. Each step may affect several targets, and the same target can contribute more than once. The evaluation labels enter only after the agent chooses the queries. The intermediate scores describe the classifier if the batch ended at that step. An application can keep those predictions private until the review is sealed.

## How the agent chooses

[Pen Digits](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits) supplies raw tablet coordinates. The [data card](data/README.md) documents the conversion, licenses and exact contents. The original UNIPEN streams are packaged locally so that neither fitting nor replay downloads anything. While preparing the archive, all 10,992 requested digits in the raw records matched the labels in the supplied 8-point tables in file order. Those tables do not enter the comparison.

1. Flip the Pen Digits vertical axis for display. For UJI, start with the [original study’s preprocessing](METHODS.md#recognition). Center the bounding box and scale its longer side to 1,000 units. Ignore repeated points. The model includes jumps between strokes when computing path length. The display keeps the strokes separate.
2. Accumulate segment lengths in hundredths of a unit using integer square roots. Sample both endpoints and 14 intermediate positions at equal arc lengths by linear interpolation, rounding coordinates down. This produces a 32-component integer vector. Compare using squared Euclidean distance.
3. For each review candidate, compute the closest example of each digit in the current gallery. Pick the smallest distance, breaking initial ties by numeric digit. If d is the winning distance and r the nearest rival distance, the margin is `floor(1,000,000 × (r − d) / max(1, r))`. Low margins indicate close decisions. They are not calibrated probabilities.
4. Select a candidate without reading its reference. Adaptive selection minimizes current margin. Fixed minimizes initial margin. Novelty maximizes initial nearest distance. Break priority ties by order in the pool. For random selection, sort the sample keys by SHA-256 of `ink-{seed}-{key}`, using seeds 0 to 31 and the same orders for both galleries. The reported random result is a finite permutation average.
5. With reference feedback reveal the requested digit for this candidate. With unchecked feedback accept the current suggestion. The interactive version also permits a different digit or an abstention. Update the nearest distances for all remaining candidates using this response, even under fixed selection. An abstention uses one slot and never becomes a neighbor. The gallery resets for every group, policy and response scenario.
6. Compare the original prediction for every held-out target with the closest match after the first k decisions. A strictly closer reviewed example can override a previous one. Only wrong-to-right and right-to-wrong transitions contribute to net gain. The final owner is recorded for each change. No target is used in queue construction.

## Candidate batch sensitivity

The source comments list a digit and two integers. The second field has 30 distinct values in training and 14 in test. Pairs of the two integers are unique within each file. The last field runs from 1 through 250 with occasional gaps. These facts support the group interpretation but do not document acquisition time. The [UCI record](https://doi.org/10.24432/C5MG6K) describes writer-disjoint splits. We use the official files as provided.

Several groups share stretches of digit order. For example, the first six sample numbers in every test group have the same six labels. The scheduler uses keys for identity, stable tie order and random permutation only. The distance features exclude all identifiers. Tests check that no test digit vector exactly duplicates a gallery vector or a candidate from the same group’s evaluation batch. This cannot exclude near duplicates.

After inspecting the sample order, rotate each group’s sorted records by a fixed offset, take the first 50 of the rotated list and evaluate on the rest. In the last rotation, groups with 249 samples wrap around by one. The primary comparison is unchanged. The other four rotations favor adaptive selection in the UJI condition, with gains relative to fixed of +5, +9, +5 and +16. These [overlapping comparisons](results/digits/pools.tsv) reuse most targets. They cannot be pooled as independent replications.

## Reproduction and example

Run `python -m study.build` with the study dependencies to refit all three studies. Use `python -S -m study.build --score-only` for the stored distances. The [feature table](data/digit-paths.tsv) and the [raw model outputs](results/digits/predictions.jsonl) support independent checks.

[Open D01](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/digits.html#desk/D01/uji/adaptive) with the UJI gallery and adaptive selection. For a reference replay, enter `9 4 7 1 1 1 2 4`. The group score moves from 152 to 196 correct out of 200. Select one decision to see its downstream changes. This group had the largest gain and is an illustration. See [all 14 groups](results/digits/by-writer.tsv) before drawing conclusions.

The original and test galleries differ in size, collection protocol and writers. The benchmark isolates selection rules within a gallery. Real review difficulty, timing, fatigue and reliance on hints are unmeasured. The causal effect of changing a review is exact only inside this deterministic classifier.
