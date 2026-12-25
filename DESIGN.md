# Study design

A transcription agent receives a sheet of handwritten letters. It can ask a reviewer to read eight of 52 glyphs. Can it use the answers to improve its next sheet from the same writer? Which eight should it choose?

## Primary comparison

Use [UJI Pen Characters v2](https://doi.org/10.24432/C5FG8S). Preserve the supplied 40 training and 20 test writers, session order and letter case. Restrict both sessions to the 52 ASCII letters. A page is a constructed batch from one session. No language context is available.

Rank the first page by smallest relative distance margin between competing classes, by largest nearest training distance, and by predicted second-page benefit. Compare with the exact expectation for a uniformly random subset. The benefit estimator learns from leave-one-writer-out examples within training only. No second-page inputs or target labels enter test-time ranking.

The primary contrast is predicted benefit minus margin sampling in **net additional correct page-two letters at eight reviews per writer**. Report rescues and regressions separately, paired by writer. Use writer bootstrap intervals to show uncertainty. Also report page-one fixes, the full budget curve, and an upper bound from a hindsight ranking. These are exploratory comparisons.

## Transfer rule

A frozen nearest-neighbor classifier transcribes both pages. Find each second-page letter’s closest first-page example, regardless of review status. If that example is closer than the frozen match and has a review label, use its label. Otherwise keep the frozen prediction. No search for a more distant reviewed fallback. This makes each intervention additive and lets us trace a changed prediction to one decision.

## Feedback assumptions

Use the recorded character as an idealized response to a query. Stress-test reviewers accepting mistaken proposals and compare learning only from edits against learning from approvals too. Rejecting an unreadable item spends one slot and provides no example. Interactive decisions stay separate from the benchmark. No claim about the accuracy, speed or preferences of human reviewers follows from this simulation.
