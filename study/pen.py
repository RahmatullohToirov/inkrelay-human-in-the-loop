"""Parse Pen Digits UNIPEN and fit nearest-class galleries on integer paths."""

from collections import defaultdict
from hashlib import sha256
from math import isqrt
from string import digits
from zipfile import ZipFile

from .corpus import ROOT, parse
from .repack import DIGESTS

POOL = 50
GALLERIES = ("uji", "pen")


def read_split(split, source=ROOT / "data/pendigits.zip"):
    if split not in DIGESTS:
        raise ValueError("Unknown digit split")
    with ZipFile(source) as archive:
        raw = archive.read("pendigits-orig." + split)
    if sha256(raw).hexdigest() != DIGESTS[split]:
        raise ValueError("Pen Digits checksum mismatch")
    records = []
    seen = set()
    for body in raw.decode("ascii").split(".SEGMENT DIGIT")[1:]:
        lines = iter(body.strip().splitlines())
        span, marker, quoted = next(lines).split()
        tag, label, writer, sample = next(lines).split()
        writer, sample = int(writer), int(sample)
        if (
            tag != ".COMMENT"
            or marker != "?"
            or quoted != '"' + label + '"'
            or len(label) != 1
            or label not in digits
        ):
            raise ValueError("Unexpected label record")
        if (writer, sample) in seen or not 1 <= sample <= 250:
            raise ValueError("Invalid group/sample pair")
        seen.add((writer, sample))
        ink = []
        for line in lines:
            if line == ".PEN_DOWN":
                ink.append([])
            elif not line.startswith(".") and line.strip():
                x, y = map(int, line.split())
                ink[-1].append((x, 500 - y))
        ends = list(map(int, span.split("-")))
        if not all(ink) or len(ink) != ends[-1] - ends[0] + 1:
            raise ValueError("Invalid stroke range")
        records.append((writer, sample, label, ink))
    count, groups = {"tra": (7494, 30), "tes": (3498, 14)}[split]
    if len(records) != count or {r[0] for r in records} != set(range(1, groups + 1)):
        raise ValueError("Unexpected Pen Digits split")
    return records


def vector(ink):
    """Sample 16 evenly spaced points by arc length, including inter-stroke jumps."""
    xy = [point for stroke in ink for point in stroke]
    xs, ys = zip(*xy)
    left, top = min(xs), min(ys)
    w, h = max(xs) - left, max(ys) - top
    width = max(w, h, 1)
    # Equal scale on both axes. Center the shorter dimension.
    norm = [
        ((2 * (x - left) - w) * 500 // width, (2 * (y - top) - h) * 500 // width)
        for x, y in xy
    ]
    path = [norm[0]]
    arc = [0]
    for x, y in norm[1:]:
        a, b = path[-1]
        if (x, y) != (a, b):
            arc.append(arc[-1] + isqrt(((x - a) ** 2 + (y - b) ** 2) * 10000))
            path.append((x, y))
    if len(path) == 1:
        return [0] * 32
    out = []
    j = 1
    for i in range(16):
        t = i * arc[-1]
        while 15 * arc[j] < t:
            j += 1
        num = t - 15 * arc[j - 1]
        den = 15 * (arc[j] - arc[j - 1])
        out.extend(a + (b - a) * num // den for a, b in zip(path[j - 1], path[j]))
    return out


def galleries():
    source = [
        (g.label, g.ink) for g in parse(alphabet=digits) if g.writer.startswith("trn_")
    ]
    target = [(label, ink) for _, _, label, ink in read_split("tra")]
    if len(source) != 800:
        raise ValueError("UJI training gallery size")
    result = {}
    for name, samples in zip(GALLERIES, (source, target), strict=True):
        classes = defaultdict(list)
        for label, ink in samples:
            classes[label].append(vector(ink))
        result[name] = classes
    return result


def fit_digits():
    import numpy as np
    from .model import distances

    groups = defaultdict(list)
    for writer, sample, label, ink in sorted(read_split("tes")):
        groups[writer].append(dict(sample=sample, truth=label, ink=ink, x=vector(ink)))
    galleries_by_source = galleries()
    pages = []
    for writer, rows in groups.items():
        x = np.asarray([r["x"] for r in rows], dtype=np.int64)
        for name, classes in galleries_by_source.items():
            scores = np.stack(
                [
                    distances(x, np.asarray(classes[label], dtype=np.int64)).min(1)
                    for label in digits
                ],
                axis=1,
            )
            for row, ds in zip(rows, scores.tolist(), strict=True):
                row[name] = ds
        pages.append(
            dict(writer=f"D{writer:02}", pool=rows[:POOL], targets=rows[POOL:])
        )
    return pages


def digit_paths():
    """Portable supervised table. Only x00 through y15 are model inputs."""
    columns = [f"{axis}{i:02}" for i in range(16) for axis in "xy"]

    def example(source, group, sample, role, label, ink):
        return dict(
            source=source,
            group=group,
            sample=sample,
            role=role,
            label=label,
            **dict(zip(columns, vector(ink), strict=True)),
        )

    for i, glyph in enumerate(parse(alphabet=digits), 1):
        if glyph.writer.startswith("trn_"):
            yield example("uji", glyph.writer, i, "gallery", glyph.label, glyph.ink)
    for split in ("tra", "tes"):
        counts = defaultdict(int)
        for writer, sample, label, ink in sorted(read_split(split)):
            counts[writer] += 1
            group = ("T" if split == "tra" else "D") + f"{writer:02}"
            role = (
                "gallery"
                if split == "tra"
                else ("pool" if counts[writer] <= POOL else "target")
            )
            yield example("pen", group, sample, role, label, ink)
