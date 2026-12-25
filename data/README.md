# Data card

[UJI Pen Characters (Version 2)](https://archive.ics.uci.edu/dataset/177/uji+pen+characters+version+2) by F. Prat, M. Castro, D. Llorens, A. Marzal and J. Vilar (2008). UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C5FG8S) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

`uji.zip` is the [original archive](https://archive.ics.uci.edu/static/public/177/uji+pen+characters+version+2.zip) with a shorter filename. Its SHA-256 digest is `0881b522911b99d9922820289441b50fd3d307f71cd7f9cc70e86872424a5f90`. It includes upstream documentation in `uji2.names`.

The archive contains 11,640 isolated pen traces from 60 writers. Each writer contributed 97 characters in two sessions. Two tasks partition all samples using the same original writer split.

| Task | Classes per session | Training samples from 40 writers | Evaluation samples from 20 writers |
|---|---:|---:|---:|
| [Letters](../METHODS.md) | 52 ASCII letters | 4,160 | 2,080 |
| [Transfer](../TRANSFER.md) | 10 digits, 14 accented letters and 21 other marks | 3,600 | 1,800 |

Each writer contributes 194 samples across both tasks. No sample appears in both tasks. The shared writers mean that the second task is not an independent population replication. Each task fits a separate recognition gallery. The original ranking policy is also applied unchanged to the transfer task.

The original [predictions](../results/predictions.jsonl) and [transfer predictions](../results/transfer/predictions.jsonl) each contain one JSON object per evaluation writer. The fields `first` and `second` contain ordered samples. `ink` lists strokes and their coordinates, `truth` is the requested character, `pred` the gallery prediction, `rival` the closest alternative class, `d` the squared gallery distance and `margin` the relative class margin in millionths. On page two, `owner` points to the nearest page-one item, `gap` is the gallery distance minus that item’s distance and `closer` lists page-one positions strictly closer than the gallery. Array offsets start at zero. `order` contains complete queue permutations. The test labels are public for scoring and never supplied to the ranking function.

The explorer contains derived coordinates scaled to tenths of a millimetre, with repeated adjacent points removed. Character identities are retained for scoring, letter positions shuffled within each session and model outputs added. The visual replay shows stroke order. No pen timing was recorded. The archive, derived strokes and depictions of them retain CC BY 4.0 attribution. The code license is separate.

The target is what the writer was asked to write. A glyph can have several plausible readings, particularly when upper and lower case look alike. These samples were collected in a constrained tablet task at two sites. They do not establish performance on scanned documents or continuous handwriting.

## Pen Digits

E. Alpaydin and F. Alimoglu (1996), [Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

`pendigits.zip` contains the two original UNIPEN text files, decompressed and repacked for cross-platform Python replay. No records were removed. The optional conversion checks all 10,992 raw labels in row order against the normalized tables in the [original archive](https://archive.ics.uci.edu/static/public/81/pen+based+recognition+of+handwritten+digits.zip). Run `python -m study.repack downloaded.zip new.zip` with gzip available. The [conversion script](../study/repack.py) records SHA-256 digests for the upstream zip and both decompressed streams. Normal replay uses the included zip and requires neither network access nor gzip.

The official training and test files contain 7,494 and 3,498 samples respectively. Writer-independent evaluation is the intended use of the test file. Group and sample IDs are inferred from the comments. Group numbers restart within each split. Test groups are prefixed D to distinguish them from the UJI writers. See the [digit protocol](../DIGITS.md) for limits. The explorer renders adapted pen coordinates with a flipped vertical axis. It preserves stroke boundaries and shows no timing. The original and adapted data retain CC BY 4.0 attribution.

## Ready-to-use digit features

[`digit-paths.tsv`](digit-paths.tsv) contains 11,792 labeled rows. The first 800 are digit samples from the original UJI training group, already counted in the transfer study. The remaining 10,992 come from Pen Digits. Counting each source example once across all studies gives **22,632**. The converted table and images add no new handwriting.

| Source | Role | Rows | Use |
|---|---|---:|---|
| UJI | gallery | 800 | Cross-collection reference examples |
| Pen Digits | gallery | 7,494 | Within-collection reference examples |
| Pen Digits | pool | 700 | Fifty candidates in each of 14 groups |
| Pen Digits | target | 2,798 | Evaluation only |

Use only the 32 coordinate columns, `x00, y00` through `x15, y15`, as model features. `label` is the digit, including zero. The group, sample, role and source fields are metadata. Never use them to predict a digit. Some sample numbers have highly correlated targets across groups. The UJI sample field is an ordinal in the filtered digit stream. Pen Digits uses the original comment number. Join on the triple `source, group, sample`. The table uses the primary candidate batch. See [feature construction and batch controls](../DIGITS.md).

[Digit predictions](../results/digits/predictions.jsonl) contain the review pool and targets per group. Each object includes raw adapted strokes, the feature vector `x`, and two arrays of ten minimum squared distances in 0–9 order, `uji` and `pen`. The accompanying [query traces](../results/digits/queries.jsonl) list the first eight decisions for all nonrandom configurations. These are simulated responses. The interactive desk does not collect user decisions.
