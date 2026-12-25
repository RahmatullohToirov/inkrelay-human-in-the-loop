"""Nearest exemplars and a training-only model of the value of a review."""

from collections import defaultdict
import numpy as np

from .corpus import ALPHABET

N = len(ALPHABET)
FEATURES = [
    "distance",
    "margin",
    "support",
    "separation",
    "strokes",
    "width",
    "height",
    "case_rival",
    "margin_squared",
    "distance_margin",
]


def raster(g):
    """Two integer views, one retaining baseline position and one centered."""
    points = [p for stroke in g.ink for p in stroke]
    xs, ys = zip(*points)
    cx, cy = (max(xs) + min(xs)) // 2, (max(ys) + min(ys)) // 2
    scale = max(max(xs) - min(xs), max(ys) - min(ys), 10)
    ink = []
    for stroke in g.ink:
        ink.append(stroke[0])
        for (x, y), (a, b) in zip(stroke, stroke[1:]):
            n = 1 + max(abs(x - a), abs(y - b)) // 3
            ink.extend(
                (x + (a - x) * i // n, y + (b - y) * i // n) for i in range(1, n + 1)
            )
    xy = np.asarray(ink) - [cx, cy]
    relative = xy * 120 // scale + [72, 108]
    aligned = xy + [72, cy]
    grids = []
    for coords in (relative, aligned):
        # Bilinear splat, max-pool visits so slow strokes have no extra weight.
        grid = np.zeros((20, 14), dtype=np.int64)
        (x, y), (rx, ry) = (part.T for part in np.divmod(coords + 6, 12))
        for dx, wx in ((0, 12 - rx), (1, rx)):
            for dy, wy in ((0, 12 - ry), (1, ry)):
                np.maximum.at(
                    grid, ((y + dy).clip(0, 19), (x + dx).clip(0, 13)), wx * wy
                )
        grids.append(grid.ravel())
    return np.concatenate(grids)


def distances(x, y):
    # Integer arithmetic keeps ties exact across BLAS implementations.
    return (
        (x * x).sum(1)[:, None] + (y * y).sum(1) - 2 * np.einsum("ik,jk->ij", x, y)
    ).astype(np.int64)


def panel(batch, within, reference, labels, size=N):
    """Two pages of predictions. Only page one can supply ranking features."""
    rows = []
    for j, (g, dist) in enumerate(zip(batch, reference)):
        index = int(dist.argmin())
        pred = str(labels[index])
        other = int(np.where(labels != pred, dist, np.iinfo(np.int64).max).argmin())
        rival = str(labels[other])
        d = int(dist[index])
        margin = round(1_000_000 * (int(dist[other]) - d) / max(int(dist[other]), 1))
        row = dict(ink=g.ink, truth=g.label, pred=pred, rival=rival, d=d, margin=margin)
        if j < size:
            x, y = zip(*[p for s in g.ink for p in s])
            support = sum(labels[np.argsort(dist, kind="stable")[:9]] == pred)
            near = np.partition(within[j, :size], 1)[1]
            m = margin / 1e6
            row["features"] = [
                d,
                m,
                int(support),
                int(near),
                len(g.ink),
                max(x) - min(x),
                max(y) - min(y),
                int(pred.lower() == rival.lower()),
                m * m,
                d * m,
            ]
        else:
            owner = int(within[j, :size].argmin())
            gap = d - int(within[j, owner])
            row.update(
                owner=owner,
                gap=gap,
                closer=[
                    int(i)
                    for i in np.argsort(within[j, :size], kind="stable")
                    if within[j, i] < d
                ],
            )
        rows.append(row)
    return dict(
        writer=batch[0].writer.split("_")[-1],
        site=batch[0].writer.split("_")[1],
        first=rows[:size],
        second=rows[size:],
    )


def gains(page):
    """Signed change per source item under a perfect review. For training or scoring only."""
    net = [0] * len(page["first"])
    for target in page["second"]:
        if target["gap"] > 0:
            i = target["owner"]
            truth = target["truth"]
            net[i] += int(page["first"][i]["truth"] == truth) - int(
                target["pred"] == truth
            )
    return net


def fit(pages):
    """Ridge regression of signed downstream gain on standardized page-one features."""
    X = np.asarray([row["features"] for p in pages for row in p["first"]])
    y = np.asarray([n for p in pages for n in gains(p)])
    mu = X.mean(0)
    sd = X.std(0)
    sd[sd == 0] = 1
    Z = (X - mu) / sd
    weights = np.linalg.solve(
        np.einsum("ki,kj->ij", Z, Z) + 100 * np.eye(Z.shape[1]),
        np.einsum("ki,k->i", Z, y - y.mean()),
    )
    return dict(
        features=FEATURES,
        mean=mu.round(9).tolist(),
        scale=sd.round(9).tolist(),
        weights=weights.round(9).tolist(),
        intercept=round(float(y.mean()), 9),
        examples=len(y),
        penalty=100,
    )


def priorities(first, model):
    """Return fixed rankings. No second session or answer key is required."""
    for row in first:
        terms = zip(
            row["features"],
            model["mean"],
            model["scale"],
            model["weights"],
            strict=True,
        )
        row["benefit"] = round(
            1e6 * (model["intercept"] + sum((v - m) * w / s for v, m, s, w in terms))
        )
    return {
        k: sorted(range(len(first)), key=lambda i: sign * first[i][field])
        for k, field, sign in (
            ("margin", "margin", 1),
            ("novelty", "d", -1),
            ("learned", "benefit", -1),
        )
    }


def run(glyphs, *, size=N):
    groups = defaultdict(list)
    for g in glyphs:
        groups[g.writer].append(g)
    train = [w for w in groups if w.startswith("trn_")]
    test = [w for w in groups if w.startswith("tst_")]
    if (
        len(train) != 40
        or len(test) != 20
        or any(len(g) != 2 * size for g in groups.values())
    ):
        raise ValueError("Incomplete writer split")
    matrix = {w: np.stack([raster(g) for g in groups[w]]) for w in groups}
    gallery = np.vstack([matrix[w] for w in train])
    tags = np.repeat(train, 2 * size)
    labels = np.array([g.label for w in train for g in groups[w]])

    def predict(writer):
        x = matrix[writer]
        keep = tags != writer
        return panel(
            groups[writer],
            distances(x, x),
            distances(x, gallery[keep]),
            labels[keep],
            size,
        )

    model = fit([predict(w) for w in train])
    pages = []
    for writer in test:
        page = predict(writer)
        page["order"] = priorities(page["first"], model)
        pages.append(page)
    return model, pages
