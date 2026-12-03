| | Plain small model | Prompt-tuned (GEPA) | Fine-tuned (LoRA) | Big model (reference) |
|---|---|---|---|---|
| Fields filled in correctly | 95.1% | 98.3% | 99.9% | 100% |
| ...on a page layout never seen in tuning | 96.6% | 99.6% | 99.8% | 100% |
| Documents with all 9 fields right | 68.8% | 86.2% | 98.8% | 100% |
| Rows that break the spreadsheet format | 5% | 0% | 0% | 0% |
| Total right when payments/old balances are listed | 89.7% | 97.4% | 100% | 100% |
| Answers the script couldn't read | 0 | 0 | 0 | 0 |
| Seconds per document (median) | 0.37 s | 0.39 s | 0.39 s | 1.6 s |

Per field (% right):

| Field | Plain small model | Prompt-tuned (GEPA) | Fine-tuned (LoRA) | Big model (reference) |
|---|---|---|---|---|
| `doc_type` | 97.5% | 98.8% | 100% | 100% |
| `document_number` | 100% | 96.2% | 100% | 100% |
| `date` | 88.8% | 92.5% | 100% | 100% |
| `customer_name` | 100% | 100% | 100% | 100% |
| `service_address` | 100% | 100% | 100% | 100% |
| `po_number` | 75% | 98.8% | 98.8% | 100% |
| `subtotal` | 100% | 100% | 100% | 100% |
| `tax` | 100% | 100% | 100% | 100% |
| `total` | 95% | 98.8% | 100% | 100% |
