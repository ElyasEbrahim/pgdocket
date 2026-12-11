# pgdocket check: `bench.complaints`

*Question:* **Which financial product is this consumer complaint about?**

- Text sent: `narrative` · labels: `product`
- Backend `http://laya:8000/v1/systemone` · model `laya` · 1 row(s) per request
- 500 labeled rows sampled from 2,000 in scope (table: 2,000 rows) · 2026-10-30T10:10:54+00:00 · docket 0.1.0a2 · re-analysed 2026-12-11T12:57:06+00:00 with docket 0.1.0a2 (no API calls)

## Recommendations

1. **Don't read the raw scores as probabilities.** Calibration error is 0.189; after a one-parameter calibrator fitted on these labels it is 0.074.
2. **No threshold reaches 90.0 % precision with this many labels.** Giving each answer its own threshold still accepts 36.4 % of rows, each answer with precision ≥ 90.0 %: *credit reporting* (182 rows) (`pgdocket calibrate --per-answer`; see *Precision per answer*).

## How many rows have each answer

Of the 2,000 rows in scope, by your 500 labels (95 % intervals). The check judges only the labelled rows, so these come from the labels alone: the interval `pgdocket estimate` gives when every judged row is labelled. Once the ledger judges every row, `pgdocket estimate` narrows them with the model's answers.

| answer | labelled | estimate | 95 % interval |
| --- | ---: | ---: | ---: |
| credit reporting | 297 | 1,188 | 1,102 – 1,274 |
| debt collection | 64 | 256 | 197 – 315 |
| mortgage | 24 | 96 | 58 – 134 |
| credit card | 38 | 152 | 105 – 199 |
| checking or savings account | 41 | 164 | 116 – 212 |
| student loan | 10 | 40 | 15 – 65 |
| money transfer or virtual currency | 12 | 48 | 21 – 75 |
| vehicle loan or lease | 7 | 28 | 7 – 72 (betting) |
| payday, title, or personal loan | 7 | 28 | 7 – 68 (betting) |

(betting): fewer than 10 labelled rows with or without that answer, so the interval is by betting: valid at any number of labels, and wider.

## Agreement with your labels

| measure | value |
| --- | ---: |
| accuracy | 65.0 % [60.8 %, 69.0 %] |
| macro-F1 | 0.507 |

| option | labeled | answered | recall | precision |
| --- | ---: | ---: | ---: | ---: |
| credit reporting | 297 | 215 | 67.0 % | 92.6 % |
| debt collection | 64 | 133 | 71.9 % | 34.6 % |
| mortgage | 24 | 28 | 87.5 % | 75.0 % |
| credit card | 38 | 78 | 78.9 % | 38.5 % |
| checking or savings account | 41 | 28 | 43.9 % | 64.3 % |
| student loan | 10 | 6 | 40.0 % | 66.7 % |
| money transfer or virtual currency | 12 | 5 | 25.0 % | 60.0 % |
| vehicle loan or lease | 7 | 6 | 57.1 % | 66.7 % |
| payday, title, or personal loan | 7 | 1 | 0.0 % | 0.0 % |

Most common disagreements (label → answer): credit reporting → debt collection (57); credit reporting → credit card (29); checking or savings account → debt collection (11); checking or savings account → credit card (10); debt collection → credit reporting (10)

## Calibration

Calibration error (ECE): **0.189** raw [0.157, 0.234] → **0.074** after calibration (out-of-fold, zeros clamped, then temperature 1.82).

The backend gave the labeled answer a probability of exactly 0 on 3 rows; zeros are clamped before calibrating.

Raw:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.2–0.3 | 5 | 0.28 | 0.60 |
| 0.3–0.4 | 9 | 0.37 | 0.00 |
| 0.4–0.5 | 26 | 0.46 | 0.42 |
| 0.5–0.6 | 44 | 0.55 | 0.50 |
| 0.6–0.7 | 38 | 0.66 | 0.53 |
| 0.7–0.8 | 54 | 0.75 | 0.52 |
| 0.8–0.9 | 67 | 0.85 | 0.63 |
| 0.9–1.0 | 257 | 0.97 | 0.77 |

Calibrated:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.1–0.2 | 1 | 0.18 | 0.00 |
| 0.2–0.3 | 16 | 0.25 | 0.19 |
| 0.3–0.4 | 59 | 0.35 | 0.53 |
| 0.4–0.5 | 73 | 0.45 | 0.47 |
| 0.5–0.6 | 67 | 0.55 | 0.63 |
| 0.6–0.7 | 60 | 0.65 | 0.62 |
| 0.7–0.8 | 60 | 0.74 | 0.68 |
| 0.8–0.9 | 83 | 0.85 | 0.88 |
| 0.9–1.0 | 81 | 0.94 | 0.79 |

## Threshold

Thresholds were tested from strictest to loosest (accepting 5 %, 10 %, … of rows, starting at 58 rows so the target is provable); the loosest one whose precision is ≥ 90.0 % at 95 % confidence (one-sided Clopper–Pearson) is chosen. This assumes the labeled sample is representative of the rows it will be applied to. Thresholds apply to the model's own score (top probability, or yes-probability), which doesn't depend on the labels, so the guarantee holds exactly; `pgdocket calibrate` stores the same kind of threshold.

| threshold | accepted | coverage | precision | 95 % lower bound |
| ---: | ---: | ---: | ---: | ---: |
| 0.995 | 75 | 15.0 % | 77.3 % | 68.0 % |

What each precision target allows (each with the same 95 % guarantee):

| precision target | share of rows auto-accepted | threshold |
| ---: | ---: | ---: |
| 95.0 % | 0.0 % | – |
| 90.0 % | 0.0 % | – |
| 85.0 % | 0.0 % | – |
| 80.0 % | 0.0 % | – |
| 75.0 % | 0.0 % | – |
| 70.0 % | 0.0 % | – |

### Precision per answer

No single threshold reaches 90.0 %, but some answers do on a threshold of their own (36.4 % of all rows together; `pgdocket calibrate --per-answer`).

| answer | answered | own threshold | own guarantee accepts |
| --- | ---: | ---: | ---: |
| credit reporting | 215 | 0.692 | 182 |
| debt collection | 133 | – | 0 |
| credit card | 78 | – | 0 |
| checking or savings account | 28 | – | 0 |
| mortgage | 28 | – | 0 |
| student loan | 6 | – | 0 |
| vehicle loan or lease | 6 | – | 0 |
| money transfer or virtual currency | 5 | – | 0 |
| payday, title, or personal loan | 1 | – | 0 |

## Cost

- This check: 500 requests, 134,150 input tokens, 171 s; no API cost (free backend: the price is the hardware it runs on).

---
*Generated by `pgdocket check`. The report contains no row text; per-row answers are in `judgments.jsonl` next to it, keyed by your primary key.*
