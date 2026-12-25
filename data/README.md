# Data card

[UJI Pen Characters (Version 2)](https://archive.ics.uci.edu/dataset/177/uji+pen+characters+version+2) by F. Prat, M. Castro, D. Llorens, A. Marzal and J. Vilar (2008). UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C5FG8S) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

`uji.zip` is the [original archive](https://archive.ics.uci.edu/static/public/177/uji+pen+characters+version+2.zip) with a shorter filename. Its SHA-256 digest is `0881b522911b99d9922820289441b50fd3d307f71cd7f9cc70e86872424a5f90`. It includes upstream documentation in `uji2.names`.

The archive contains 11,640 isolated pen traces from 60 writers. Each writer contributed 97 characters in two sessions. The benchmark selects both cases of A–Z, giving 6,240 examples. It excludes digits, accented letters and punctuation. Each writer contributes 104 letters. The original writer split gives 4,160 training and 2,080 evaluation examples. No third session or unobserved alphabet is available.

The explorer contains derived coordinates scaled to tenths of a millimetre, with repeated adjacent points removed. Character identities are retained for scoring, letter positions shuffled within each session and model outputs added. The visual replay shows stroke order. No pen timing was recorded. The archive, derived strokes and depictions of them retain CC BY 4.0 attribution. The code license is separate.

The target is what the writer was asked to write. A glyph can have several plausible readings, particularly when upper and lower case look alike. These samples were collected in a constrained tablet task at two sites. They do not establish performance on scanned documents or continuous handwriting.
