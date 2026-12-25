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
