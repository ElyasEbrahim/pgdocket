# pgdocket check: `bench.complaints`

*Question:* **Which financial product is this consumer complaint about?**

- Text sent: `narrative` · labels: `product`
- Backend `https://api.typesafe.ai/v1/systemone` · model `jev-1.13.0` · 1 row(s) per request
- 500 labeled rows sampled from 2,000 in scope (table: 2,000 rows) · 2026-10-19T14:03:21+00:00 · docket 0.0.1 · re-analysed 2026-12-11T12:57:05+00:00 with docket 0.1.0a2 (no API calls)

## Recommendations

1. **Don't read the raw scores as probabilities.** Calibration error is 0.133; after a one-parameter calibrator fitted on these labels it is 0.037.
2. **No threshold reaches 90.0 % precision with this many labels.** The highest target that can be guaranteed here is 85.0 %, for 70.2 % of rows (see the table under Threshold). Giving each answer its own threshold still accepts 51.2 % of rows, each answer with precision ≥ 90.0 %: *credit reporting* (256 rows) (`pgdocket calibrate --per-answer`; see *Precision per answer*).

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
| accuracy | 79.8 % [76.2 %, 83.4 %] |
| macro-F1 | 0.734 |

| option | labeled | answered | recall | precision |
| --- | ---: | ---: | ---: | ---: |
| credit reporting | 297 | 256 | 80.8 % | 93.8 % |
| debt collection | 64 | 56 | 64.1 % | 73.2 % |
| mortgage | 24 | 28 | 100.0 % | 85.7 % |
| credit card | 38 | 77 | 92.1 % | 45.5 % |
| checking or savings account | 41 | 46 | 82.9 % | 73.9 % |
| student loan | 10 | 12 | 80.0 % | 66.7 % |
| money transfer or virtual currency | 12 | 7 | 50.0 % | 85.7 % |
| vehicle loan or lease | 7 | 7 | 71.4 % | 71.4 % |
| payday, title, or personal loan | 7 | 11 | 85.7 % | 54.5 % |

Most common disagreements (label → answer): credit reporting → credit card (33); credit reporting → debt collection (12); debt collection → credit reporting (12); money transfer or virtual currency → checking or savings account (5); checking or savings account → credit card (5)

## Calibration

Calibration error (ECE): **0.133** raw [0.108, 0.171] → **0.037** after calibration (out-of-fold, zeros clamped, then temperature 1.25).

The backend gave the labeled answer a probability of exactly 0 on 30 rows; zeros are clamped before calibrating.

Raw:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.3–0.4 | 1 | 0.33 | 1.00 |
| 0.4–0.5 | 7 | 0.45 | 0.57 |
| 0.5–0.6 | 16 | 0.55 | 0.56 |
| 0.6–0.7 | 33 | 0.65 | 0.55 |
| 0.7–0.8 | 21 | 0.76 | 0.57 |
| 0.8–0.9 | 44 | 0.85 | 0.61 |
| 0.9–1.0 | 378 | 0.99 | 0.87 |

Calibrated:

| confidence | rows | stated | observed |
| --- | ---: | ---: | ---: |
| 0.3–0.4 | 4 | 0.35 | 0.50 |
| 0.4–0.5 | 14 | 0.46 | 0.50 |
| 0.5–0.6 | 39 | 0.55 | 0.56 |
| 0.6–0.7 | 35 | 0.66 | 0.66 |
| 0.7–0.8 | 37 | 0.75 | 0.54 |
| 0.8–0.9 | 324 | 0.88 | 0.87 |
| 0.9–1.0 | 47 | 0.90 | 0.94 |

## Threshold

Thresholds were tested from strictest to loosest (accepting 5 %, 10 %, … of rows, starting at 58 rows so the target is provable); the loosest one whose precision is ≥ 90.0 % at 95 % confidence (one-sided Clopper–Pearson) is chosen. This assumes the labeled sample is representative of the rows it will be applied to. Thresholds apply to the model's own score (top probability, or yes-probability), which doesn't depend on the labels, so the guarantee holds exactly; `pgdocket calibrate` stores the same kind of threshold.

| threshold | accepted | coverage | precision | 95 % lower bound |
| ---: | ---: | ---: | ---: | ---: |
| 1.000 | 254 | 50.8 % | 91.7 % | 88.3 % |

What each precision target allows (each with the same 95 % guarantee):

| precision target | share of rows auto-accepted | threshold |
| ---: | ---: | ---: |
| 95.0 % | 0.0 % | – |
| 90.0 % | 0.0 % | – |
| 85.0 % | 70.2 % | 0.950 |
| 80.0 % | 85.6 % | 0.790 |
| 75.0 % | 100.0 % | 0.330 |
| 70.0 % | 100.0 % | 0.330 |

### Precision per answer

No single threshold reaches 90.0 %, but some answers do on a threshold of their own (51.2 % of all rows together; `pgdocket calibrate --per-answer`).

| answer | answered | own threshold | own guarantee accepts |
| --- | ---: | ---: | ---: |
| credit reporting | 256 | 0.400 | 256 |
| credit card | 77 | – | 0 |
| debt collection | 56 | – | 0 |
| checking or savings account | 46 | – | 0 |
| mortgage | 28 | – | 0 |
| student loan | 12 | – | 0 |
| payday, title, or personal loan | 11 | – | 0 |
| money transfer or virtual currency | 7 | – | 0 |
| vehicle loan or lease | 7 | – | 0 |

## Cost

- This check: 500 requests, 284,396 input tokens, ≈ $0.0119, 11 s.
- 569 tokens per row → whole table (2,000 rows) ≈ $0.05; ≈ $24 per million rows (jev-1.13 list price).

---
*Generated by `pgdocket check`. The report contains no row text; per-row answers are in `judgments.jsonl` next to it, keyed by your primary key.*
