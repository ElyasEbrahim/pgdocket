# pgdocket check: `demo.k8s_issues`

*Question:* **Which Kubernetes SIG (special interest group) should handle this issue?**

- Text sent: `title, body` · labels: `sig`
- Backend `https://api.typesafe.ai/v1/systemone` · model `jev-1.13.0` · 1 row(s) per request
- 500 labeled rows sampled from 2,550 in scope (table: 3,884 rows) · 2026-10-19T14:05:39+00:00 · docket 0.0.1 · re-analysed 2026-12-11T12:57:05+00:00 with docket 0.1.0a2 (no API calls)

## Recommendations

1. **Don't read the raw scores as probabilities.** Calibration error is 0.073; after a one-parameter calibrator fitted on these labels it is 0.029.
2. **Auto-accept answers whose model's top probability is ≥ 0.77.** That covers 90.0 % of rows, with precision ≥ 90.0 % at 95 % confidence (observed 92.4 %). Send the rest to a person.
3. **Don't auto-accept every answer.** The guarantee holds for the accepted rows together, but these answers are below 90.0 %: *testing* (7 of 13 right, at most 77.6 %). Send them to a person, label more of their rows, or give each answer its own guarantee (`pgdocket calibrate --per-answer`: 48.2 % of rows here). See *Precision per answer*.
4. **Judge one row per request.** Sending 20 rows per request changed 15.0 % of answers.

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
| accuracy | 88.8 % [86.0 %, 91.4 %] |
| macro-F1 | 0.832 |

| option | labeled | answered | recall | precision |
| --- | ---: | ---: | ---: | ---: |
| node | 167 | 162 | 91.0 % | 93.8 % |
| api-machinery | 114 | 120 | 92.1 % | 87.5 % |
| scheduling | 64 | 56 | 85.9 % | 98.2 % |
| network | 43 | 42 | 90.7 % | 92.9 % |
| storage | 34 | 33 | 91.2 % | 93.9 % |
| apps | 23 | 19 | 69.6 % | 84.2 % |
| auth | 17 | 14 | 58.8 % | 71.4 % |
| cli | 15 | 17 | 100.0 % | 88.2 % |
| testing | 9 | 20 | 88.9 % | 40.0 % |
| instrumentation | 14 | 17 | 92.9 % | 76.5 % |

Most common disagreements (label → answer): node → api-machinery (5); node → testing (5); auth → node (4); apps → testing (3); api-machinery → auth (3)

## Calibration

Calibration error (ECE): **0.073** raw [0.053, 0.098] → **0.029** after calibration (out-of-fold, zeros clamped, then temperature 1.00).

The backend gave the labeled answer a probability of exactly 0 on 7 rows; zeros are clamped before calibrating.

Raw:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.4–0.5 | 5 | 0.46 | 0.80 |
| 0.5–0.6 | 25 | 0.54 | 0.60 |
| 0.6–0.7 | 15 | 0.66 | 0.33 |
| 0.7–0.8 | 16 | 0.77 | 0.88 |
| 0.8–0.9 | 35 | 0.85 | 0.77 |
| 0.9–1.0 | 404 | 0.99 | 0.94 |

Calibrated:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.3–0.4 | 1 | 0.39 | 1.00 |
| 0.4–0.5 | 10 | 0.47 | 0.80 |
| 0.5–0.6 | 21 | 0.54 | 0.48 |
| 0.6–0.7 | 14 | 0.65 | 0.43 |
| 0.7–0.8 | 27 | 0.76 | 0.78 |
| 0.8–0.9 | 43 | 0.86 | 0.77 |
| 0.9–1.0 | 384 | 0.95 | 0.95 |

## Threshold

Thresholds were tested from strictest to loosest (accepting 5 %, 10 %, … of rows, starting at 58 rows so the target is provable); the loosest one whose precision is ≥ 90.0 % at 95 % confidence (one-sided Clopper–Pearson) is chosen. This assumes the labeled sample is representative of the rows it will be applied to. Thresholds apply to the model's own score (top probability, or yes-probability), which doesn't depend on the labels, so the guarantee holds exactly; `pgdocket calibrate` stores the same kind of threshold.

| threshold | accepted | coverage | precision | 95 % lower bound |
| ---: | ---: | ---: | ---: | ---: |
| 1.000 | 279 | 55.8 % | 98.9 % | 97.2 % |
| 0.990 | 328 | 65.6 % | 96.6 % | 94.5 % |
| 0.970 | 356 | 71.2 % | 96.1 % | 93.9 % |
| 0.950 | 376 | 75.2 % | 94.9 % | 92.7 % |
| 0.900 | 404 | 80.8 % | 93.8 % | 91.5 % |
| 0.849 | 425 | 85.0 % | 93.2 % | 90.8 % |
| 0.769 | 450 | 90.0 % | 92.4 % | 90.1 % |
| 0.560 | 476 | 95.2 % | 89.7 % | 87.1 % |

What each precision target allows (each with the same 95 % guarantee):

| precision target | share of rows auto-accepted | threshold |
| ---: | ---: | ---: |
| 95.0 % | 55.8 % | 1.000 |
| 90.0 % | 90.0 % | 0.769 |
| 85.0 % | 100.0 % | 0.400 |
| 80.0 % | 100.0 % | 0.400 |
| 75.0 % | 100.0 % | 0.400 |
| 70.0 % | 100.0 % | 0.400 |

### Precision per answer

Rows the threshold accepts, by the model's answer, with one-sided 95 % Clopper–Pearson bounds. ⚠ marks answers whose upper bound is below 90.0 %. *Own guarantee* is what the answer would get with its own threshold (48.2 % of all rows together).

| answer | answered | accepted | right | lower bound | upper bound | own guarantee accepts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| node | 162 | 147 | 95.9 % | 92.1 % | 98.2 % | 145 |
| api-machinery | 120 | 113 | 91.2 % | 85.5 % | 95.1 % | 96 |
| scheduling | 56 | 54 | 100.0 % | 94.6 % | 100.0 % | 0 |
| network | 42 | 39 | 94.9 % | 84.7 % | 99.1 % | 0 |
| storage | 33 | 28 | 96.4 % | 84.1 % | 99.8 % | 0 |
| testing ⚠ | 20 | 13 | 53.8 % | 28.7 % | 77.6 % | 0 |
| apps | 19 | 17 | 82.4 % | 60.4 % | 95.0 % | 0 |
| cli | 17 | 16 | 87.5 % | 65.6 % | 97.7 % | 0 |
| instrumentation | 17 | 13 | 76.9 % | 50.5 % | 93.4 % | 0 |
| auth | 14 | 10 | 90.0 % | 60.6 % | 99.5 % | 0 |

## Consistency

| test | rows | answers that changed |
| --- | ---: | ---: |
| same request again | 100 | 1.0 % |
| 20 rows per request instead of 1 | 100 | 15.0 % |

On those rows, accuracy with 1 row per request: 88.0 %; with 20: 80.0 %.

## Cost

- This check: 605 requests, 695,045 input tokens, ≈ $0.0292, 18 s.
- 1019 tokens per row → whole table (3,884 rows) ≈ $0.17; ≈ $43 per million rows (jev-1.13 list price).

---
*Generated by `pgdocket check`. The report contains no row text; per-row answers are in `judgments.jsonl` next to it, keyed by your primary key.*
