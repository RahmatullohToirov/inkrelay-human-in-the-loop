"""Parse the frozen UJI archive and preserve the original writer split."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
import string
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "0881b522911b99d9922820289441b50fd3d307f71cd7f9cc70e86872424a5f90"
ALPHABET = string.ascii_letters
FAMILIES = {
    "digits": string.digits,
    "accented": "ÁÉÍÑÓÚÜáéíñóúü",
    "marks": """!"$%'(),-.:;<>?@¡ªº¿€""",
}
EXTRA = "".join(FAMILIES.values())


@dataclass(frozen=True)
class Glyph:
    writer: str
    session: int
    label: str
    ink: list[list[tuple[int, int]]]


def parse(archive=ROOT / "data/uji.zip", *, alphabet=ALPHABET):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected UJI archive digest")
    with ZipFile(archive) as z:
        text = z.read("ujipenchars2.txt").decode("utf-8")
    lines = iter(s for s in text.splitlines() if s.strip() and not s.startswith("//"))
    pages = {}
    for line in lines:
        word, label, key = line.split()
        writer, session = key.split("-")
        tag, count = next(lines).split()
        if (word, tag) != ("WORD", "NUMSTROKES"):
            raise ValueError(line)
        units = {"UJI": 100, "UPV": 152}[writer.split("_")[1]]
        ink = []
        for _ in range(int(count)):
            header, n, mark, *values = next(lines).split()
            if (header, mark, len(values)) != ("POINTS", "#", int(n) * 2):
                raise ValueError("Invalid points")
            points = iter(round(int(v) * 10 / units) for v in values)
            stroke = []
            for point in zip(points, points):
                if not stroke or stroke[-1] != point:
                    stroke.append(point)
            ink.append(stroke)
        pages.setdefault((writer, int(session)), []).append(
            Glyph(writer, int(session), label, ink)
        )
    if len(pages) != 120 or sum(map(len, pages.values())) != 11640:
        raise ValueError("Wrong corpus size")
    letters = []
    for key, page in sorted(pages.items()):
        if len({g.label for g in page}) != 97:
            raise ValueError(key)

        # The file is ordered by character. Permute positions separately for every page.
        def position(item):
            return hashlib.sha256(f"ink-{key[0]}-{key[1]}-{item[0]}".encode()).digest()

        selected = [
            g for _, g in sorted(enumerate(page), key=position) if g.label in alphabet
        ]
        if set(g.label for g in selected) != set(alphabet):
            raise ValueError("Incomplete character set")
        letters.extend(selected)
    return letters
