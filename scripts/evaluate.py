"""Step 4: run one system over the test documents and save every answer.

Systems: baseline (small model, plain instructions), gepa (small model, tuned prompt), lora (fine-tuned
small model), reference (big model, plain instructions).
Output: results/predictions-<system>.jsonl
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dspy  # noqa: E402

from extractor import config, data, llm, task  # noqa: E402

SYSTEMS = {
    "baseline": lambda: (config.STUDENT, None),
    "gepa": lambda: (config.STUDENT, (config.RESULTS / "gepa_instructions.txt").read_text(encoding="utf-8")),
    "lora": lambda: (config.LORA_MODEL, None),
    "reference": lambda: (config.TEACHER, None),
}


def run(system, split="test"):
    model, instructions = SYSTEMS[system]()
    program = task.make_program(instructions)
    rows = data.load(split)
    config.RESULTS.mkdir(exist_ok=True)
    out_path = config.RESULTS / f"predictions-{system}.jsonl"
    with dspy.context(lm=llm.dspy_lm(model), adapter=dspy.ChatAdapter()):
        program(document_text=rows[0]["text"])               # warm-up: load the model before timing
        with open(out_path, "w", encoding="utf-8", newline="\n") as out:
            for i, r in enumerate(rows, 1):
                t0 = time.perf_counter()
                try:
                    p = program(document_text=r["text"])
                    got = {f: (getattr(p, f, None) or "").strip() for f in task.FIELDS}
                    problems = task.well_formed(p)
                    ok = True
                except Exception as e:                          # a broken answer counts against the system
                    got, problems, ok = {f: "" for f in task.FIELDS}, [f"unparseable: {type(e).__name__}"], False
                secs = time.perf_counter() - t0
                correct = {f: task.field_correct(f, r[f], got[f]) for f in task.FIELDS}
                rec = {"id": r["id"], "layout": r["layout"], "tricky": r["tricky"], "unseen": r["unseen_layout"], "parsed": ok,
                       "seconds": round(secs, 3), "got": got, "correct": correct, "format_problems": problems}
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                print(f"{i:3d}/{len(rows)} {system:9s} {sum(correct.values())}/{len(task.FIELDS)} fields"
                      f"{'' if not problems else '  [format]'}  {secs:4.1f}s", flush=True)
    return out_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("system", choices=SYSTEMS)
    ap.add_argument("--split", default="test")
    a = ap.parse_args()
    llm.gpu_check()
    print("saved", run(a.system, a.split))
