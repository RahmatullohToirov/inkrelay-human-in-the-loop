"""Identify the exact bytes used as inputs when skipping model fitting."""

from hashlib import sha256
import json
from .corpus import ROOT

# These are the two fitted policies and three raw prediction streams.
# Pin them independently of the files that --score-only regenerates.
PINS = {
    "results/model.json": "19bbc75d35d59c3e26b7248ab7a787a95d91bbe5a748f5a3688059fd36ce5202",
    "results/transfer/model.json": "6281a6d666f362dae0a1e06770bf0070830a2d5a338e3b6e2b91dd6ee935b52f",
    "results/predictions.jsonl": "8fd4f49bc122776c3286b27a9a68cd0313f9c03e0754f0d6fb19db31fea1844a",
    "results/transfer/predictions.jsonl": "fb1e26b41b622f5c6bfb9d6dceccbb2efd48f410d8e58eaa92c0cd91eac21255",
    "results/digits/predictions.jsonl": "70483e82ed43f781c8f762ffa3ceca5bce8a53b690c1cbb25ca7466c488e70d6",
}


def verify(name, raw):
    if sha256(raw).hexdigest() != PINS[name]:
        raise ValueError(f"Checksum mismatch in {name}")
    return raw


def load(name):
    return verify(name, (ROOT / name).read_bytes())


def predictions(folder):
    return [
        json.loads(line) for line in load(folder + "/predictions.jsonl").splitlines()
    ]


def model_text(model):
    return json.dumps(model, indent=2) + "\n"
