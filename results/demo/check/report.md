# pgdocket check: `demo.k8s_issues`

*Question:* **Which Kubernetes SIG (special interest group) should handle this issue?**

- Text sent: `title, body` · labels: `sig`
- Backend `http://recorder:8090/v1/systemone` · model `jev-1.14.0` · 1 row(s) per request
- 500 labeled rows sampled from 2,550 in scope (table: 3,884 rows) · 2026-12-14T12:03:19+00:00 · docket 0.1.0a2

## Recommendations

1. **Don't read the raw scores as probabilities.** Calibration error is 0.071; after a one-parameter calibrator fitted on these labels it is 0.040.
2. **Auto-accept answers whose model's top probability is ≥ 0.73.** That covers 90.2 % of rows, with precision ≥ 90.0 % at 95 % confidence (observed 92.5 %). Send the rest to a person.
3. **Don't auto-accept every answer.** The guarantee holds for the accepted rows together, but these answers are below 90.0 %: *testing* (7 of 11 right, at most 86.5 %). Send them to a person, label more of their rows, or give each answer its own guarantee (`pgdocket calibrate --per-answer`: 50.2 % of rows here). See *Precision per answer*.

## How many rows have each answer

Of the 2,550 rows in scope, by your 500 labels (95 % intervals). The check judges only the labelled rows, so these come from the labels alone: the interval `pgdocket estimate` gives when every judged row is labelled. Once the ledger judges every row, `pgdocket estimate` narrows them with the model's answers.

| answer | labelled | estimate | 95 % interval |
| --- | ---: | ---: | ---: |
| node | 167 | 852 | 746 – 957 |
| api-machinery | 114 | 581 | 488 – 675 |
| scheduling | 64 | 326 | 252 – 401 |
| network | 43 | 219 | 157 – 282 |
| storage | 34 | 173 | 117 – 230 |
| apps | 23 | 117 | 70 – 164 |
| auth | 17 | 87 | 46 – 127 |
| cli | 15 | 76 | 38 – 115 |
| testing | 9 | 46 | 12 – 103 (betting) |
| instrumentation | 14 | 71 | 34 – 108 |

(betting): fewer than 10 labelled rows with or without that answer, so the interval is by betting: valid at any number of labels, and wider.

## Agreement with your labels

| measure | value |
| --- | ---: |
| accuracy | 88.4 % [85.6 %, 90.8 %] |
| macro-F1 | 0.830 |

| option | labeled | answered | recall | precision |
| --- | ---: | ---: | ---: | ---: |
| node | 167 | 166 | 92.2 % | 92.8 % |
| api-machinery | 114 | 122 | 91.2 % | 85.2 % |
| scheduling | 64 | 56 | 85.9 % | 98.2 % |
| network | 43 | 43 | 90.7 % | 90.7 % |
| storage | 34 | 30 | 85.3 % | 96.7 % |
| apps | 23 | 19 | 69.6 % | 84.2 % |
| auth | 17 | 14 | 58.8 % | 71.4 % |
| cli | 15 | 17 | 100.0 % | 88.2 % |
| testing | 9 | 17 | 88.9 % | 47.1 % |
| instrumentation | 14 | 16 | 85.7 % | 75.0 % |

Most common disagreements (label → answer): node → api-machinery (6); storage → node (5); auth → node (4); scheduling → api-machinery (4); api-machinery → auth (3)

## Calibration

Calibration error (ECE): **0.071** raw [0.053, 0.099] → **0.040** after calibration (out-of-fold, zeros clamped, then temperature 1.00).

The backend gave the labeled answer a probability of exactly 0 on 6 rows; zeros are clamped before calibrating.

Raw:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.3–0.4 | 2 | 0.39 | 1.00 |
| 0.4–0.5 | 6 | 0.47 | 0.50 |
| 0.5–0.6 | 18 | 0.56 | 0.33 |
| 0.6–0.7 | 19 | 0.67 | 0.74 |
| 0.7–0.8 | 26 | 0.76 | 0.65 |
| 0.8–0.9 | 29 | 0.84 | 0.83 |
| 0.9–1.0 | 400 | 0.99 | 0.94 |

Calibrated:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.3–0.4 | 3 | 0.38 | 1.00 |
| 0.4–0.5 | 8 | 0.48 | 0.50 |
| 0.5–0.6 | 17 | 0.56 | 0.35 |
| 0.6–0.7 | 19 | 0.66 | 0.63 |
| 0.7–0.8 | 36 | 0.75 | 0.78 |
| 0.8–0.9 | 35 | 0.86 | 0.80 |
| 0.9–1.0 | 382 | 0.95 | 0.95 |

## Threshold

Thresholds were tested from strictest to loosest (accepting 5 %, 10 %, … of rows, starting at 58 rows so the target is provable); the loosest one whose precision is ≥ 90.0 % at 95 % confidence (one-sided Clopper–Pearson) is chosen. This assumes the labeled sample is representative of the rows it will be applied to. Thresholds apply to the model's own score (top probability, or yes-probability), which doesn't depend on the labels, so the guarantee holds exactly; `pgdocket calibrate` stores the same kind of threshold.

| threshold | accepted | coverage | precision | 95 % lower bound |
| ---: | ---: | ---: | ---: | ---: |
| 1.000 | 270 | 54.0 % | 98.9 % | 97.2 % |
| 0.990 | 320 | 64.0 % | 97.8 % | 95.9 % |
| 0.980 | 341 | 68.2 % | 97.4 % | 95.4 % |
| 0.970 | 357 | 71.4 % | 96.1 % | 93.9 % |
| 0.940 | 380 | 76.0 % | 94.7 % | 92.4 % |
| 0.898 | 400 | 80.0 % | 94.0 % | 91.7 % |
| 0.810 | 427 | 85.4 % | 93.2 % | 90.9 % |
| 0.730 | 451 | 90.2 % | 92.5 % | 90.1 % |
| 0.600 | 476 | 95.2 % | 90.8 % | 88.3 % |

What each precision target allows (each with the same 95 % guarantee):

| precision target | share of rows auto-accepted | threshold |
| ---: | ---: | ---: |
| 95.0 % | 68.2 % | 0.980 |
| 90.0 % | 90.2 % | 0.730 |
| 85.0 % | 100.0 % | 0.380 |
| 80.0 % | 100.0 % | 0.380 |
| 75.0 % | 100.0 % | 0.380 |
| 70.0 % | 100.0 % | 0.380 |

### Precision per answer

Rows the threshold accepts, by the model's answer, with one-sided 95 % Clopper–Pearson bounds. ⚠ marks answers whose upper bound is below 90.0 %. *Own guarantee* is what the answer would get with its own threshold (50.2 % of all rows together).

| answer | answered | accepted | right | lower bound | upper bound | own guarantee accepts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| node | 166 | 148 | 95.9 % | 92.2 % | 98.2 % | 158 |
| api-machinery | 122 | 114 | 90.4 % | 84.5 % | 94.5 % | 93 |
| scheduling | 56 | 53 | 100.0 % | 94.5 % | 100.0 % | 0 |
| network | 43 | 38 | 97.4 % | 88.1 % | 99.9 % | 0 |
| storage | 30 | 26 | 96.2 % | 83.0 % | 99.8 % | 0 |
| apps | 19 | 17 | 82.4 % | 60.4 % | 95.0 % | 0 |
| cli | 17 | 17 | 88.2 % | 67.4 % | 97.9 % | 0 |
| testing ⚠ | 17 | 11 | 63.6 % | 35.0 % | 86.5 % | 0 |
| instrumentation | 16 | 14 | 78.6 % | 53.4 % | 93.9 % | 0 |
| auth | 14 | 13 | 76.9 % | 50.5 % | 93.4 % | 0 |

## Cost

- This check: 500 requests, 509,587 input tokens, 1 s; no API cost (free backend: the price is the hardware it runs on).

---
*Generated by `pgdocket check`. The report contains no row text; per-row answers are in `judgments.jsonl` next to it, keyed by your primary key.*
