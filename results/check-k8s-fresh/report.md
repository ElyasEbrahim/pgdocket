# pgdocket check: `demo.k8s_fresh`

*Question:* **Which Kubernetes SIG (special interest group) should handle this issue?**

- Text sent: `title, body` · labels: `sig`
- Backend `http://recorder:8090/v1/systemone` · model `jev-1.14.0` · 1 row(s) per request
- 261 labeled rows sampled from 261 in scope (table: 261 rows) · 2026-12-14T11:54:48+00:00 · docket 0.1.0a2

## Recommendations

1. Raw scores are already reasonably calibrated here (error 0.022).
2. **Auto-accept answers whose model's top probability is ≥ 0.45.** That covers 100.0 % of rows, with precision ≥ 90.0 % at 95 % confidence (observed 94.6 %). Send the rest to a person.

## How many rows have each answer

Of the 261 rows in scope, by your 261 labels (95 % intervals). The check judges only the labelled rows, so these come from the labels alone: the interval `pgdocket estimate` gives when every judged row is labelled. Once the ledger judges every row, `pgdocket estimate` narrows them with the model's answers.

| answer | labelled | estimate | 95 % interval |
| --- | ---: | ---: | ---: |
| node | 72 | 72 | 72 – 72 |
| api-machinery | 64 | 64 | 64 – 64 |
| scheduling | 40 | 40 | 40 – 40 |
| network | 13 | 13 | 13 – 13 |
| storage | 16 | 16 | 16 – 16 |
| apps | 20 | 20 | 20 – 20 |
| auth | 7 | 7 | 7 – 7 |
| cli | 22 | 22 | 22 – 22 |
| testing | 3 | 3 | 3 – 3 |
| instrumentation | 4 | 4 | 4 – 4 |

## Agreement with your labels

| measure | value |
| --- | ---: |
| accuracy | 94.6 % [92.0 %, 96.9 %] |
| macro-F1 | 0.927 |

| option | labeled | answered | recall | precision |
| --- | ---: | ---: | ---: | ---: |
| node | 72 | 72 | 98.6 % | 98.6 % |
| api-machinery | 64 | 69 | 93.8 % | 87.0 % |
| scheduling | 40 | 40 | 97.5 % | 97.5 % |
| network | 13 | 12 | 92.3 % | 100.0 % |
| storage | 16 | 16 | 100.0 % | 100.0 % |
| apps | 20 | 20 | 95.0 % | 95.0 % |
| auth | 7 | 4 | 57.1 % | 100.0 % |
| cli | 22 | 22 | 90.9 % | 90.9 % |
| testing | 3 | 3 | 100.0 % | 100.0 % |
| instrumentation | 4 | 3 | 75.0 % | 100.0 % |

Most common disagreements (label → answer): auth → api-machinery (3); cli → api-machinery (2); api-machinery → cli (2); apps → api-machinery (1); network → api-machinery (1)

## Calibration

Calibration error (ECE): **0.022** raw [0.017, 0.050] → **0.029** after calibration (out-of-fold, zeros clamped, then temperature 0.80).

The backend gave the labeled answer a probability of exactly 0 on 2 rows; zeros are clamped before calibrating.

Raw:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.4–0.5 | 1 | 0.45 | 1.00 |
| 0.5–0.6 | 9 | 0.56 | 0.33 |
| 0.6–0.7 | 4 | 0.65 | 1.00 |
| 0.7–0.8 | 8 | 0.74 | 0.62 |
| 0.8–0.9 | 11 | 0.87 | 1.00 |
| 0.9–1.0 | 228 | 0.99 | 0.98 |

Calibrated:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.4–0.5 | 1 | 0.47 | 1.00 |
| 0.5–0.6 | 7 | 0.55 | 0.29 |
| 0.6–0.7 | 5 | 0.64 | 0.80 |
| 0.7–0.8 | 5 | 0.76 | 0.40 |
| 0.8–0.9 | 8 | 0.85 | 1.00 |
| 0.9–1.0 | 235 | 0.98 | 0.98 |

## Threshold

Thresholds were tested from strictest to loosest (accepting 5 %, 10 %, … of rows, starting at 58 rows so the target is provable); the loosest one whose precision is ≥ 90.0 % at 95 % confidence (one-sided Clopper–Pearson) is chosen. This assumes the labeled sample is representative of the rows it will be applied to. Thresholds apply to the model's own score (top probability, or yes-probability), which doesn't depend on the labels, so the guarantee holds exactly; `pgdocket calibrate` stores the same kind of threshold.

| threshold | accepted | coverage | precision | 95 % lower bound |
| ---: | ---: | ---: | ---: | ---: |
| 1.000 | 160 | 61.3 % | 99.4 % | 97.1 % |
| 0.990 | 189 | 72.4 % | 98.9 % | 96.7 % |
| 0.980 | 201 | 77.0 % | 99.0 % | 96.9 % |
| 0.960 | 213 | 81.6 % | 99.1 % | 97.1 % |
| 0.930 | 222 | 85.1 % | 98.6 % | 96.5 % |
| 0.860 | 236 | 90.4 % | 97.9 % | 95.6 % |
| 0.680 | 247 | 94.6 % | 96.8 % | 94.2 % |
| 0.450 | 261 | 100.0 % | 94.6 % | 91.7 % |

What each precision target allows (each with the same 95 % guarantee):

| precision target | share of rows auto-accepted | threshold |
| ---: | ---: | ---: |
| 95.0 % | 90.4 % | 0.860 |
| 90.0 % | 100.0 % | 0.450 |
| 85.0 % | 100.0 % | 0.450 |
| 80.0 % | 100.0 % | 0.450 |
| 75.0 % | 100.0 % | 0.450 |
| 70.0 % | 100.0 % | 0.450 |

### Precision per answer

Rows the threshold accepts, by the model's answer, with one-sided 95 % Clopper–Pearson bounds. ⚠ marks answers whose upper bound is below 90.0 %. *Own guarantee* is what the answer would get with its own threshold (27.6 % of all rows together).

| answer | answered | accepted | right | lower bound | upper bound | own guarantee accepts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| node | 72 | 72 | 98.6 % | 93.6 % | 99.9 % | 72 |
| api-machinery | 69 | 69 | 87.0 % | 78.3 % | 93.0 % | 0 |
| scheduling | 40 | 40 | 97.5 % | 88.7 % | 99.9 % | 0 |
| cli | 22 | 22 | 90.9 % | 74.1 % | 98.4 % | 0 |
| apps | 20 | 20 | 95.0 % | 78.4 % | 99.7 % | 0 |
| storage | 16 | 16 | 100.0 % | 82.9 % | 100.0 % | 0 |
| network | 12 | 12 | 100.0 % | 77.9 % | 100.0 % | 0 |
| auth | 4 | 4 | 100.0 % | 47.3 % | 100.0 % | 0 |
| instrumentation | 3 | 3 | 100.0 % | 36.8 % | 100.0 % | 0 |
| testing | 3 | 3 | 100.0 % | 36.8 % | 100.0 % | 0 |

## Cost

- This check: 261 requests, 279,158 input tokens, 30 s; no API cost (free backend: the price is the hardware it runs on).

---
*Generated by `pgdocket check`. The report contains no row text; per-row answers are in `judgments.jsonl` next to it, keyed by your primary key.*
