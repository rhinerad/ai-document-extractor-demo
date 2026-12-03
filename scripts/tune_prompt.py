"""Step 2: prompt tuning with DSPy GEPA (train and val documents only; never the test set).

Output: results/gepa_instructions.txt and results/gepa_log.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dspy  # noqa: E402

from extractor import config, data, llm, task  # noqa: E402


def metric(gold, pred, trace=None, pred_name=None, pred_trace=None):
    """Score 0-1: the share of the nine fields that are right, minus a penalty if the row isn't spreadsheet-ready.
    The feedback names each wrong field and the right value, which is what GEPA's reflection model reads."""
    notes, right = [], 0
    for f in task.FIELDS:
        got = getattr(pred, f, None)
        if task.field_correct(f, gold[f], got):
            right += 1
        else:
            notes.append(f"{f}: answered {got!r}, should be {gold[f]!r}.")
    problems = task.well_formed(pred)
    score = right / len(task.FIELDS) - (0.2 if problems else 0.0)
    notes += [f"Format problem: {p}." for p in problems]
    return dspy.Prediction(score=round(max(score, 0.0), 3), feedback=" ".join(notes) or "All nine fields right.")


def main():
    llm.gpu_check()
    dspy.configure(lm=llm.dspy_lm(config.STUDENT), adapter=dspy.ChatAdapter())
    train, val = data.examples("train"), data.examples("val")
    optimizer = dspy.GEPA(metric=metric, auto="light", num_threads=1, track_stats=True, seed=config.SEED,
                          reflection_lm=llm.dspy_lm(config.TEACHER, temperature=1.0, max_tokens=4000))
    tuned = optimizer.compile(task.make_program(), trainset=train, valset=val)
    instructions = tuned.signature.instructions
    config.RESULTS.mkdir(exist_ok=True)
    (config.RESULTS / "gepa_instructions.txt").write_text(instructions, encoding="utf-8", newline="\n")
    r = tuned.detailed_results
    log = {"student": config.STUDENT, "reflection_model": config.TEACHER, "budget": "auto=light",
           "train_docs": len(train), "val_docs": len(val),
           "val_scores_per_candidate": list(r.val_aggregate_scores),
           "best_candidate": r.best_idx, "metric_calls": r.total_metric_calls}
    (config.RESULTS / "gepa_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps(log, indent=2))
    print("\nTuned instructions:\n" + instructions)


if __name__ == "__main__":
    main()
