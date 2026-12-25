# What is one review worth on the next page?

The [design](DESIGN.md) defines a within-writer comparison. The experimental unit is a writer. Each writer contributes one pair of sessions. Every policy sees the same model output and has the same budget. The initial design commit records the intended comparison before the first fit. It is a local design record with no independent preregistration.

## Material and split

Use [UJI Pen Characters v2](https://doi.org/10.24432/C5FG8S), released by F. Prat, M. Castro, D. Llorens, A. Marzal and J. Vilar. The [source description](https://archive.ics.uci.edu/dataset/177/uji+pen+characters+version+2) identifies two sessions, site-dependent coordinate units and training and test writer groups. [The data card](data/README.md) lists the license, digest and exclusions.

For each writer, session 01 serves as the review batch and 02 as the transfer batch. Each page has one of every upper and lowercase ASCII letter. The classifier makes independent predictions, without constraining them to form an alphabet. To avoid presenting the file’s character order, sort each session’s original positions by a deterministic digest of the writer, session and position. Keep the letters in that shuffled order. IDs are zero-based positions in this filtered page. The page label in the browser counts from one.

## Recognition

1. Convert the samples from 100 or 152 units per millimetre at UJI and UPV respectively to tenths of a millimetre. Deduplicate adjacent points within a stroke. Interpolate integer points on long segments. Keep pen lifts.
2. Compute two rasters. The centered view scales the longer side to 12 mm with a 1 mm denominator floor. The baseline view retains physical scale and vertical position while horizontally centering the ink. Both use a 14 by 20 grid at 1.2 mm spacing, with boundary clipping. Each point contributes integer bilinear weights to four neighbors. Keep the maximum weight per cell to reduce sensitivity to repeated visits.
3. Concatenate the views to a 560-element vector. Compute squared Euclidean distances with integer arithmetic. Use the nearest reference letter. The nearest example of a different class is the rival. Ties follow stable gallery order. See [model.py](study/model.py).

The final gallery contains both sessions from the 40 training writers. The 20 evaluation writers never enter the gallery or the policy fit. Accuracy before review was 678/1,040 on session 01 and 634/1,040 on session 02. The task measures marginal review value with this particular classifier.

## Review selection

Choose a fixed queue for each first page. A review returns the requested letter in the main simulation, even if a reader could reasonably see something else. A confirmed suggestion and a correction both create memory. No decisions are available before the queue is selected.

| Policy | Order |
|---|---|
| Margin | Smallest relative gap between nearest and rival squared distances, `(rival − nearest) / max(rival, 1)` |
| Novelty | Largest squared distance to the nearest training example |
| Learned gain | Largest predicted change in correct second-page letters |
| Uniform | Expected outcome when drawing exactly k distinct items uniformly |
| Hindsight | Largest realized net change using future input and labels, for a bound only |

The first three orders are stable under ties. Margin and learned scores use integer millionths. The learned score can be negative and is not a probability. The [full trace](results/predictions.jsonl) includes truth for scoring. The [ranker test](tests/test_model.py) reconstructs the policy without truth or second-page data.

### Training the gain estimator

Hold out each training writer in turn. Use the other 39 writers’ 4,056 examples to transcribe both sessions of the held-out writer. For each first-page item, use its reference answer alone to compute the signed difference in correct second-page predictions. This is the regression target. Pool the 40 folds to obtain 2,080 training rows.

The predictors are nearest distance, relative margin, number of neighbors among the closest nine voting for the winning class, distance to the nearest other first-page glyph, stroke count, width, height, a case-only rival indicator, squared margin, and distance times margin. Standardize using population means and standard deviations over training rows. Center targets, solve ridge regression with a penalty of 100 on the sum-of-squares scale, and retain the target mean as intercept. There is no cross-validation search over penalties. The [fitted coefficients](results/model.json) and standardization constants are rounded to nine decimals before scoring.

## Transfer and accounting

For each page-two glyph, find its nearest page-one neighbor, with ties resolved by page position. It owns this transfer opportunity. Use the owner’s reviewed label only when its squared distance is **strictly smaller** than that of the frozen gallery match. An unselected owner or abstention leaves the frozen reading intact. A review may own zero or multiple later opportunities. The choice of owner is independent of the selection policy.

A rescue changes an incorrect reading to a correct one. A regression changes a correct reading to a wrong one. Wrong-to-wrong changes count in neither category. Net gain is rescues minus regressions. An approval is a valid intervention if the model would otherwise misread the next sample. Page-one fixes count selected initial errors corrected immediately.

Since each target has one owner, the joint net change equals the sum of the selected owners’ changes. Under uniform sampling every item has inclusion probability k/52. Multiplying the all-reviewed total by this probability gives the exact expectation. No random draw is needed. Sorting by realized owner gains gives the hindsight bound for **exactly k** reviews. Its curve can decrease when the budget forces harmful transfers. Tests compare joint and additive scoring for each writer, each implementable policy and budgets 0 through 52.

## Primary comparison

The estimand is the mean across writers of learned minus margin net gain at k = 8. Resample 20 paired writer differences with replacement 10,000 times via Python `Random(177).choices`. Use ranks 250 and 9,750 of the ordered bootstrap means for the percentile interval. Conditional on this trained model and these sites, the estimate is +0.15 letters per writer, with interval [−0.40, +0.70]. A different training sample could add uncertainty beyond this interval. The other budgets and controls are descriptive.

## What if the reviewer or memory changes?

The [budget table](results/budgets.tsv) includes two alternatives to ideal feedback. In `edits_only`, the simulated reviewer supplies correct answers but approvals leave no memory. In `accept_all` every proposal is saved even if wrong. These endpoints give sensitivity checks without assuming any observed rate of reviewer error. For learned gain at eight reviews, 36 predictions changed, 33 were rescued and three changed between incorrect labels. Keeping edits alone rescued 24. Accepting everything gained zero net letters.

After the initial run, two [additional controls](results/controls.tsv) check dependence on the transfer rule and case. The `reviewed` variant searches for the nearest eligible reviewed neighbor instead of assigning a fixed owner. The `folded` variant scores after converting both readings and targets to lowercase. It retains the original case-sensitive queue and memory. Uniform expectations and hindsight bounds above apply to the fixed rule.

| Learned gain, eight reviews | All reference answers | Edits only |
|---|---:|---:|
| Fixed owner, exact case | +33 | +24 |
| Nearest reviewed, exact case | +33 | +25 |
| Fixed owner, case folded | +32 | +23 |
| Nearest reviewed, case folded | +32 | +24 |

## Inspect a change

[Open W14](https://rahmatullohtoirov.github.io/inkrelay-human-in-the-loop/#desk/W14/learned) and read the eight samples. For a reference replay, the queue labels in order are `f K d h M g a G`. The first item has key 37. Changing the proposed `j` to `f` fixes page-two position 3, initially read as `p`. Confirming the sixth proposal, `g` at key 11, fixes position 31. The desk shows them as 04 and 32. The full reference review changes 32 to 36 correct. The screen shows reference labels after review, so repeated attempts are unsuitable as blinded evaluations.

## Limits

Twenty test writers, one pair of sessions each and one classifier make generalization uncertain. Session order, letter inventory, a balanced alphabet and drawing guides constrain the task. The page-one batch must be available together to compute the separation feature. The desk replays the original stroke order at an illustrative speed. It does not measure writing time. The human review API supports abstention, but the main simulation always supplies a label. A comparison with consenting reviewers would need a separate protocol, especially for ambiguity and anchoring.
