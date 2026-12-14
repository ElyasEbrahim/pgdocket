# Comparing `triage` v1 (active) with v2 (shadow)

*2026-12-14T12:04:01+00:00* · 200 rows compared

## Verdict: **no clear difference**

- The new version changes 3.0 % of answers, against 0.5 % when the current one is simply asked again: 2.5 % more [0.5 %, 5.0 %] are due to the change.
- The versions disagree on 6 of 200 rows, all labelled: the current one was right on 3, the new one on 0, neither on 3 (exact sign test p = 0.25). Accuracy difference: -1.5 pp [-3.5 pp, +0.0 pp]. No difference is detectable: the new version is between 3.5 pp less and 0.0 pp more accurate.
- Auto-accept at ≥ 90 % precision (95 % confidence), each version calibrated on the same 200 labels as `calibrate` would use: current 100.0 % of compared rows, new 95.0 %.
- Answers whose auto-accepted rows are demonstrably below the target: current: none; new: auth, storage.
- Tokens per row: 1038 → 898 (-14 %). Promote for the saving only if losing up to 3.5 pp of accuracy is acceptable.

## What changed in the spec

| | v1 (active) | v2 (shadow) |
| --- | --- | --- |
| options | 10 options, 10 with descriptions | 10 options, 0 with descriptions |
| descriptions changed | 10 options | api-machinery, apps, auth, cli, instrumentation, network, node, scheduling, storage, testing |

## Answers that change

| | share of rows |
| --- | ---: |
| new version vs current | 3.0 % |
| current asked again (noise) | 0.5 % |
| due to the change | 2.5 % [0.5 %, 5.0 %] |

| current answer | new answer | rows |
| --- | --- | ---: |
| api-machinery | storage | 2 |
| testing | storage | 1 |
| node | network | 1 |
| api-machinery | apps | 1 |
| testing | cli | 1 |

## Accuracy

| | current | new | difference |
| --- | ---: | ---: | ---: |
| on 200 random-sample labels | 94.5 % | 93.0 % | -1.5 pp |
| right where they disagree (6 of 6 labelled) | 3 | 0 | neither: 3 · sign test p = 0.25 |
| **difference, 95 % interval** (disagreements) | | | -1.5 pp [-3.5 pp, +0.0 pp] |

## Calibration on the same 200 labels (as `calibrate` and `promote` would use them)

| | current | new |
| --- | ---: | ---: |
| calibration error, raw → calibrated | 0.041 → 0.026 | 0.055 → 0.037 |
| threshold for ≥ 90 % precision (95 % confidence) | 0.360 | 0.590 |
| compared rows it would auto-accept | 100.0 % | 95.0 % |
| answers below the target | none | auth, storage |

## Answer counts in the sample

| answer | current | new |
| --- | ---: | ---: |
| node | 75 | 74 |
| api-machinery | 47 | 44 |
| scheduling | 41 | 41 |
| auth | 9 | 9 |
| network | 8 | 9 |
| storage | 6 | 9 |
| testing | 5 | 3 |
| apps | 4 | 5 |
| cli | 4 | 5 |
| instrumentation | 1 | 1 |

Intervals are 95 % paired bootstrap intervals over rows. "Noise" is the current version re-asked on the same rows (probe judgments), so only the excess over it is attributable to the change. Where both versions give the same answer they are equally right, so the accuracy difference depends only on the rows where they disagree.
