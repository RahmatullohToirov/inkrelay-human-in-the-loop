"""Convert the upstream Unix-compress files to a portable zip. Requires gzip."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ARCHIVE = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
DIGESTS = {
    "tra": "a66225d68d7d68591e62944df1ad33b3f5aa608e2df2505844b41f5568a80da4",
    "tes": "ddb1c19e277a56c7ffe682cc024d6ab73696f9adcc1643ef9ed5aa753007e081",
}


def repack(source, target):
    if sha256(source.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("Unexpected upstream Pen Digits zip")
    payload = {}
    with ZipFile(source) as z:
        for split, digest in DIGESTS.items():
            raw = z.read("pendigits-orig." + split + ".Z")
            text = subprocess.run(
                ["gzip", "-dc"], input=raw, capture_output=True, check=True
            ).stdout
            if sha256(text).hexdigest() != digest:
                raise ValueError("Unexpected UNIPEN content")
            labels = [
                line.split()[1]
                for line in text.splitlines()
                if line.startswith(b".COMMENT")
            ]
            expected = [
                line.split(b",")[-1].strip()
                for line in z.read("pendigits." + split).splitlines()
            ]
            if labels != expected:
                raise ValueError("Companion labels disagree")
            payload[split] = text
    with ZipFile(target, "x") as z:
        for key, text in payload.items():
            z.writestr(
                ZipInfo("pendigits-orig." + key),
                text,
                compress_type=ZIP_DEFLATED,
                compresslevel=9,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    repack(args.source, args.target)
