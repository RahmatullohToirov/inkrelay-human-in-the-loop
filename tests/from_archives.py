"""Rebuild without access to a saved model, prediction, table or browser file."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def rebuild(work):
    for package in ("inkrelay", "study"):
        dest = work / package
        dest.mkdir()
        for source in (ROOT / package).glob("*.py"):
            shutil.copyfile(source, dest / source.name)
    (work / "data").mkdir()
    for name in ("uji.zip", "pendigits.zip"):
        shutil.copyfile(ROOT / "data" / name, work / "data" / name)
    subprocess.run(
        [sys.executable, "-Werror", "-m", "study.build", "--output", "fresh"],
        cwd=work,
        check=True,
    )

    expected = {
        f.relative_to(ROOT) for f in (ROOT / "results").rglob("*") if f.is_file()
    }
    expected.add(Path("data/digit-paths.tsv"))
    expected.update(
        Path("docs") / name
        for name in ("curves.js", "pages.js", "digits-data.js", "transfer-data.js")
    )
    fresh = work / "fresh"
    actual = {f.relative_to(fresh) for f in fresh.rglob("*") if f.is_file()}
    if actual != expected:
        raise SystemExit(f"Output set changed. Check {sorted(actual ^ expected)}")
    for name in sorted(expected):
        if (ROOT / name).read_bytes() != (fresh / name).read_bytes():
            raise SystemExit(f"Mismatch in {name}")
    print(f"Reproduced all {len(expected)} files using the two source archives.")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        rebuild(Path(folder))
