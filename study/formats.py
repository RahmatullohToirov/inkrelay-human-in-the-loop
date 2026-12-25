"""Deterministic output shared by both tasks."""

import csv
from io import StringIO
import json


def compact(data):
    return json.dumps(data, separators=(",", ":"), allow_nan=False)


def tsv(rows):
    f = StringIO()
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()
