"""Try it on PDFs: python demo.py [--system gepa|lora|baseline|reference] [--csv out.csv] file.pdf [...]

Pulls the text out of each PDF, fills in the nine columns, and prints the row. With --csv, the rows are also
appended to a spreadsheet file. The model is loaded first and that time is shown on its own line.
"""
import argparse
import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dspy  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from extractor import config, llm, task  # noqa: E402


def pick(system):
    if system == "gepa":
        return config.STUDENT, (config.RESULTS / "gepa_instructions.txt").read_text(encoding="utf-8")
    return {"baseline": config.STUDENT, "lora": config.LORA_MODEL, "reference": config.TEACHER}[system], None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="lora", choices=["baseline", "gepa", "lora", "reference"])
    ap.add_argument("--csv", help="append the rows to this CSV file")
    ap.add_argument("pdfs", nargs="+")
    a = ap.parse_args()
    model, instr = pick(a.system)
    t0 = time.perf_counter()
    llm.chat(model, [{"role": "user", "content": "hi"}], num_predict=1)   # load the model once
    print(f"Model loaded ({time.perf_counter() - t0:.1f} s)")
    program = task.make_program(instr)
    rows = []
    with dspy.context(lm=llm.dspy_lm(model), adapter=dspy.ChatAdapter()):
        for f in a.pdfs:
            text = "\n".join(p.extract_text() or "" for p in PdfReader(f).pages).strip()
            t0 = time.perf_counter()
            p = program(document_text=text)
            secs = time.perf_counter() - t0
            row = {k: (getattr(p, k, None) or "").strip() for k in task.FIELDS}
            problems = task.well_formed(p)
            print(f"\n{Path(f).name}   ({secs:.1f} s, {a.system})")
            for k in task.FIELDS:
                print(f"  {k:16s} {row[k]}")
            if problems:
                print("  format problems: " + "; ".join(problems))
            rows.append({"file": Path(f).name, **row})
    if a.csv:
        new = not Path(a.csv).exists()
        with open(a.csv, "a", newline="", encoding="utf-8") as out:
            w = csv.DictWriter(out, fieldnames=["file"] + task.FIELDS)
            if new:
                w.writeheader()
            w.writerows(rows)
        print(f"\n{len(rows)} row(s) added to {a.csv}")


if __name__ == "__main__":
    main()
