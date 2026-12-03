"""Load the SAMPLE DATA splits."""
import json

import dspy

from . import config
from .task import FIELDS


def load(split):
    rows = []
    with open(config.DATA / f"{split}.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if "_note" not in r:
                rows.append(r)
    return rows


def examples(split):
    return [dspy.Example(document_text=r["text"], id=r["id"], **{k: r[k] for k in FIELDS})
            .with_inputs("document_text") for r in load(split)]
