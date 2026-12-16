# Citation-faithfulness eval

Each claim is shown to the judge with only its one cited source. The judge must decide, from the source alone, whether it SUPPORTS, CONTRADICTS, or does NOT establish the claim. Gold labels are FEVER's. 60 claims, 20 per class.

| Judge model | Accuracy | Cohen's κ | False-support rate | Unsupported claims caught | p50 latency |
|---|---|---|---|---|---|
| qwen/qwen3.8-27b | 82% | 0.72 | **2%** (1/40) | 98% (39/40) | 0.0 s |
| openai/gpt-oss-20b | 83% | 0.75 | **2%** (1/40) | 98% (39/40) | 0.0 s |

- **False-support rate** is the share of claims the source does *not* support (gold CONTRADICTED or NOT_ENOUGH_INFO) that the judge still passed as SUPPORTED. For a tool that promises every sentence is backed by its citation, this is the error that reaches the reader, so it is the number to drive down.
- **Unsupported claims caught** is the complement: how many unsupported claims the judge flags for review or removal.

## qwen/qwen3.8-27b

Confusion matrix (rows = gold, columns = judge):

| gold \ judge | SUPPORTED | CONTRADICTED | NOT_ENOUGH_INFO |
|---|---|---|---|
| **SUPPORTED** | 19 | 0 | 1 |
| **CONTRADICTED** | 0 | 16 | 4 |
| **NOT_ENOUGH_INFO** | 1 | 5 | 14 |

| Verdict | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| SUPPORTED | 0.95 | 0.95 | 0.95 | 20 |
| CONTRADICTED | 0.76 | 0.80 | 0.78 | 20 |
| NOT_ENOUGH_INFO | 0.74 | 0.70 | 0.72 | 20 |

## openai/gpt-oss-20b

Confusion matrix (rows = gold, columns = judge):

| gold \ judge | SUPPORTED | CONTRADICTED | NOT_ENOUGH_INFO |
|---|---|---|---|
| **SUPPORTED** | 19 | 0 | 1 |
| **CONTRADICTED** | 0 | 17 | 3 |
| **NOT_ENOUGH_INFO** | 1 | 5 | 14 |

| Verdict | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| SUPPORTED | 0.95 | 0.95 | 0.95 | 20 |
| CONTRADICTED | 0.77 | 0.85 | 0.81 | 20 |
| NOT_ENOUGH_INFO | 0.78 | 0.70 | 0.74 | 20 |

Every disagreement with gold: [errors.md](errors.md).
