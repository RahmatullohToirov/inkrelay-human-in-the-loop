# Do the next questions change when an agent learns?

## Design before fitting

Use a second collection, [Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K), to evaluate a sequential review agent. Preserve the official split. Interpret the last two integer fields of each raw `.COMMENT` as a split-local writer group and sample number. The counts and ranges agree with the published design, but the names file does not explicitly define these fields. Treat the groups as inferred. Sort each test group by sample number. Use the first 50 available samples as the candidate pool and reserve the rest as targets. These are constructed batches, with no claim about elapsed time or independent sessions.

Compare two galleries using an identical 16-point, arc-length-resampled trajectory representation and squared Euclidean nearest-neighbor rule.

* **Across collections.** Use only the 800 digit traces of the 40 UJI training writers. Exclude UJI evaluation writers. No Pen Digits training labels enter this gallery.
* **Within collection.** Use all 7,494 Pen Digits training traces. The comparison changes both gallery size and source. It is descriptive.

For each gallery and test group, choose eight of 50 samples. A review returns the reference digit. Add its vector and label to the gallery for that group only. Predict the held-out targets using the augmented gallery. Retain the original match on exact distance ties. If two reviewed examples tie, prefer the earlier review.

Compare sequential uncertainty (recompute the relative nearest-class margin after each response), fixed uncertainty (freeze the initial order), fixed novelty (largest original nearest distance) and an average over 32 seeded uniform permutations. Evaluate budgets 0 through 50, separately reporting rescues and regressions. At eight reviews, also assess the effect of adding unchecked suggestions by replaying the same policies with the current prediction as the response at each step.

The primary contrast is sequential minus fixed net additional correct targets at eight reviews in the across-collection setting. Use the paired group bootstrap from the [first study](METHODS.md). Also report queue overlap and the number of groups where the selected sets differ. All other comparisons are exploratory. No labels or distances from evaluation targets enter the review scheduler. No real reviewer decisions are simulated as observations of human behavior.
