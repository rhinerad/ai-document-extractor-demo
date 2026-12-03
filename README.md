# Invoice and work-order PDFs to a spreadsheet, with a small local model

A demo of tuning a small AI model to do one office job: read an invoice or work-order PDF from a plumbing or HVAC company and fill in a spreadsheet row of nine columns (document type, number, date, customer, service address, PO number, subtotal, tax, total).

The model is **Qwen2.5 1.5B**. It is small enough to run on an ordinary office PC through [Ollama](https://ollama.com), so the documents never leave the building. I compare three ways of using it against a model ten times its size, all on the same 80 test PDFs that none of them saw while being tuned.

> **Sample data.** Every company, person, address, phone number and dollar amount in these PDFs was invented by [scripts/generate_data.py](scripts/generate_data.py). Nothing comes from real paperwork.

![Scoreboard: fields right, documents fully right, rows that break the spreadsheet](docs/scoreboard.png)

## Results

80 held-out test PDFs. Same documents for every system.

| | Plain small model | Prompt-tuned (GEPA) | Fine-tuned (LoRA) | Big model (reference) |
|---|---|---|---|---|
| Fields filled in correctly | 95.1% | 98.3% | **99.9%** | 100% |
| ...on a page layout never seen in tuning (52 docs) | 96.6% | 99.6% | **99.8%** | 100% |
| Documents with all 9 fields right | 68.8% | 86.2% | **98.8%** | 100% |
| Rows that break the spreadsheet format | 5% | 0% | 0% | 0% |
| Total right when payments or old balances are listed (39 docs) | 89.7% | 97.4% | **100%** | 100% |
| Seconds per document (median, model already loaded) | 0.37 | 0.39 | 0.39 | 1.6 |

Per-field numbers are in [results/scoreboard.md](results/scoreboard.md), and every answer is in `results/`. The numbers are written by [scripts/scoreboard.py](scripts/scoreboard.py) from those files, not typed in.

**What this shows**

- **The plain small model already gets most single fields right, but only 69% of whole documents.** For a spreadsheet, one wrong cell per row is the number that matters. The usual misses: writing the word "empty" when there is no PO number, picking the service date instead of the issue date, and picking the amount due (after payments or an old balance) instead of the document total.
- **Prompt tuning fixed most of that for free.** GEPA rewrote the instructions ([results/gepa_instructions.txt](results/gepa_instructions.txt)) and whole-document accuracy went from 69% to 86% with no training at all.
- **Fine-tuning closed the gap to the 14B model** (98.8% of documents fully right, against 100%) at a quarter of its time per document.
- **This task is easier than it looks in real life.** The big model scoring 100% says these sample PDFs are cleaner than real scans. See the limits.

![Demo: two sample PDFs turned into spreadsheet rows](docs/demo.gif)

## How it works

```mermaid
flowchart LR
    G["Script invents 240 invoices<br/>and work orders (4 layouts)"] --> T["PDF text extracted<br/>(pypdf)"]
    T --> SP["Split: 128 train / 32 val / 80 test<br/>(layout 4 only in test)"]
    SP --> P["GEPA: rewrite the prompt<br/>using train + val"]
    SP --> F["Fine-tune set: known answers<br/>for the 160 train + val docs"]
    F --> L["LoRA fine-tune of<br/>Qwen2.5 1.5B (Unsloth)"]
    P --> E["Score all systems<br/>on the 80 test PDFs"]
    L --> E
    E --> B["Scoreboard + chart"]
```

1. **Sample data** ([scripts/generate_data.py](scripts/generate_data.py)). A script writes 240 PDFs from 4 made-up companies in 4 page layouts, with different label wording and date formats. They include the things that trip up real extraction: a service date next to the issue date, a previous balance, payments already made, phone and license numbers. Because the script wrote them, the right answers are known exactly.
2. **Split.** One whole layout is kept out of tuning and appears only in the test set (52 of the 80 test documents), to check that the systems cope with a page design they have never seen.
3. **Prompt tuning** ([scripts/tune_prompt.py](scripts/tune_prompt.py)). [DSPy GEPA](https://dspy.ai/api/optimizers/GEPA/) runs the small model on training documents. qwen3:14b reads which fields were wrong and what they should have been, and proposes better instructions. Candidates are compared on the separate validation documents: the best scored 0.97 there, against 0.85 for the starting prompt.
4. **Fine-tuning** ([scripts/prepare_finetune.py](scripts/prepare_finetune.py), [scripts/train_lora.py](scripts/train_lora.py)). Each of the 160 training and validation documents becomes one example: the exact prompt DSPy sends, then the right nine fields. No teacher model is needed because the answers are known. A LoRA adapter is trained with [Unsloth](https://unsloth.ai) (3 epochs, under 2 minutes), exported to GGUF and loaded into Ollama.
5. **Scoring** ([scripts/evaluate.py](scripts/evaluate.py)). Every system reads the 80 test documents. Code compares each field with the right answer (numbers as numbers, dates as dates, names ignoring case and punctuation) and checks that the row could go straight into a spreadsheet.

## Quick start

You need Python (tested on 3.12), [Ollama](https://ollama.com), and an NVIDIA GPU for the full run (the demo itself runs on CPU, slowly).

```bash
git clone https://github.com/rhinerad/ai-document-extractor-demo
cd ai-document-extractor-demo
pip install -r requirements.txt
ollama pull qwen2.5:1.5b && ollama pull qwen3:14b
python run_all.py
```

`run_all.py` runs every step in order and skips any step whose output already exists, so you can stop it and start it again. The sample data and results are already in the repo; delete `results/` to score again, or pass `--fresh` to redo everything.

The fine-tune step needs a separate Python environment with Unsloth (see [requirements-train.txt](requirements-train.txt)). Point `TRAIN_PYTHON` at it before running `run_all.py`. Model names and the Ollama address are environment variables; [.env.example](.env.example) lists them with their defaults.

**Try it on PDFs:**

```bash
python demo.py --system lora --csv rows.csv examples/*.pdf     # or --system gepa / baseline / reference
```

## Limits

- **The PDFs are clean and made by a script.** They are digital PDFs with a text layer, from 4 layouts. Real paperwork includes phone photos, scans that need OCR, handwriting and dozens of vendor layouts. These numbers say the method works; they don't predict accuracy on a real business's documents. A real project would start from a few hundred of that business's own documents and add OCR.
- **The big model got everything right**, which means this test can't tell the top systems apart. A harder test set would.
- **The test set is small.** 80 documents. A difference of a point or two between systems is not meaningful; the jump from 69% to 99% of documents fully right is.
- **The fine-tune saw 3 of the 4 layouts** and still did well on the fourth, but 4 layouts is not much variety.
- **Speed was measured on one RTX 5080** with the model already loaded. The first document after starting takes longer while the model loads.

## Layout

```
data/        sample PDFs (pdfs/), their text and right answers (all/train/val/test.jsonl), fine-tune set
extractor/   the task: the nine fields, the DSPy program, field comparison and format checks
scripts/     one script per step, run in order by run_all.py
results/     tuned prompt, predictions, scoreboard
examples/    two sample PDFs for demo.py
docs/        chart and demo recording
```

## Related

- [ai-email-triage-demo](https://github.com/rhinerad/ai-email-triage-demo): the same approach for sorting and answering front-desk email.
- [soc-ticket-assistant](https://github.com/rhinerad/soc-ticket-assistant): the same approach for security alerts.

## License

MIT. See [LICENSE](LICENSE).
