# A floor on disagreements for `estimate`'s usual interval (#52)

No API calls. 6.2 minutes. Candidates D = 5, 10, 15, 20, 30; before #52, D = 0.

**Checked first.** With D = 0, #51's draws give #51's coverage in 269 of 269 cells.

## The rule (issue #52)

| D | DecideSQL, #51's draws | DecideSQL, fresh draws | pgdocket's own data (Kubernetes, CFPB) | valid |
|---|---|---|---|---|
| 0 (before #52) | cells below: 1, mean 96.82 %, lowest 91.0 % | cells below: 0, mean 96.84 %, lowest 92.0 % | cells below: 0, mean 98.85 %, lowest 93.5 % | no |
| 5 | cells below: 0, mean 97.28 %, lowest 91.8 % | cells below: 0, mean 97.29 %, lowest 92.2 % | cells below: 0, mean 98.82 %, lowest 93.9 % | yes |
| 10 | cells below: 0, mean 97.69 %, lowest 92.0 % | cells below: 0, mean 97.70 %, lowest 93.0 % | cells below: 0, mean 98.85 %, lowest 94.6 % | yes |
| 15 | cells below: 0, mean 98.02 %, lowest 92.0 % | cells below: 0, mean 97.98 %, lowest 93.2 % | cells below: 0, mean 98.84 %, lowest 94.8 % | yes |
| 20 | cells below: 0, mean 98.26 %, lowest 92.0 % | cells below: 0, mean 98.23 %, lowest 93.4 % | cells below: 0, mean 98.83 %, lowest 95.2 % | yes |
| 30 | cells below: 0, mean 98.37 %, lowest 92.2 % | cells below: 0, mean 98.32 %, lowest 92.4 % | cells below: 0, mean 98.80 %, lowest 95.3 % | yes |

**Outcome:** D = 5 is built.

## What each floor costs

Draws on betting, and the mean half-width as a share of D = 0's (worst cell in brackets):

| D | DecideSQL, #51's draws | DecideSQL, fresh draws | pgdocket's own data (Kubernetes, CFPB) |
|---|---|---|---|
| 0 | 40.3 % on betting, width 100 % (100 %) | 40.4 % on betting, width 100 % (100 %) | 59.7 % on betting, width 100 % (100 %) |
| 5 | 49.5 % on betting, width 115 % (417 %) | 49.7 % on betting, width 115 % (399 %) | 67.3 % on betting, width 104 % (192 %) |
| 10 | 61.3 % on betting, width 127 % (417 %) | 61.4 % on betting, width 127 % (399 %) | 76.0 % on betting, width 108 % (204 %) |
| 15 | 74.4 % on betting, width 140 % (417 %) | 74.3 % on betting, width 140 % (399 %) | 82.1 % on betting, width 111 % (204 %) |
| 20 | 83.6 % on betting, width 148 % (417 %) | 83.7 % on betting, width 148 % (399 %) | 86.5 % on betting, width 113 % (204 %) |
| 30 | 93.0 % on betting, width 157 % (417 %) | 93.0 % on betting, width 156 % (399 %) | 91.5 % on betting, width 116 % (204 %) |

### Lowest cells with D = 0: DecideSQL, #51's draws

| cell | yes | median disagreements | D = 0 | D = 5 | D = 10 | D = 15 | D = 20 | D = 30 |
|---|---|---|---|---|---|---|---|---|
| products/positive/llama-4-maverick-8shot/text | 74.3 % | 9 | 91.0 % | 95.0 % | 97.4 % | 97.0 % | 97.4 % | 97.4 % |
| movies/positive/llama-3.1-405b-token/data | 65.8 % | 18 | 91.8 % | 91.8 % | 92.8 % | 94.2 % | 94.2 % | 97.0 % |
| movies/positive/nli-bart/text | 50.9 % | 35 | 92.0 % | 92.0 % | 92.0 % | 92.0 % | 92.0 % | 92.2 % |
| products/negative/pplx-flash/text | 13.0 % | 8 | 92.2 % | 95.6 % | 96.6 % | 97.4 % | 98.2 % | 98.2 % |
| products/negative/gpt-oss-120b/text | 13.0 % | 9 | 92.4 % | 94.8 % | 95.0 % | 96.4 % | 97.0 % | 97.2 % |
| products/positive/elephant-1/data | 80.4 % | 12 | 92.6 % | 93.0 % | 94.0 % | 94.0 % | 96.2 % | 97.2 % |
| vehicles/towed/gliclass/text | 10.5 % | 14 | 92.8 % | 92.8 % | 93.4 % | 94.4 % | 96.2 % | 96.6 % |
| movies/positive/nli-bart/data | 65.8 % | 38 | 92.8 % | 92.8 % | 92.8 % | 92.8 % | 92.8 % | 93.6 % |

### Lowest cells with D = 0: DecideSQL, fresh draws

| cell | yes | median disagreements | D = 0 | D = 5 | D = 10 | D = 15 | D = 20 | D = 30 |
|---|---|---|---|---|---|---|---|---|
| products/negative/nli-deberta/text | 13.0 % | 11 | 92.0 % | 92.2 % | 95.0 % | 96.8 % | 98.0 % | 98.4 % |
| products/positive/gpt-oss-120b-8shot/text | 74.3 % | 7 | 92.0 % | 95.6 % | 97.6 % | 97.0 % | 97.6 % | 97.6 % |
| products/negative/gpt-4.1/data | 12.8 % | 9 | 92.2 % | 93.0 % | 96.6 % | 97.6 % | 98.0 % | 98.0 % |
| products/negative/gemini-2.5-flash/text | 13.0 % | 8 | 92.6 % | 93.8 % | 97.6 % | 98.0 % | 98.2 % | 98.2 % |
| products/negative/llama-3.1-405b-token/text | 13.0 % | 8 | 92.6 % | 96.4 % | 96.0 % | 97.2 % | 97.6 % | 97.6 % |
| products/positive/llama-3.1-405b-token/text | 74.3 % | 8 | 92.8 % | 98.2 % | 98.8 % | 98.2 % | 98.6 % | 98.6 % |
| products/positive/pplx-decider/text | 74.3 % | 10 | 92.8 % | 95.4 % | 98.6 % | 98.6 % | 98.6 % | 98.6 % |
| movies/positive/gpt-oss-120b/data | 65.8 % | 28 | 93.0 % | 93.0 % | 93.0 % | 93.2 % | 95.2 % | 95.6 % |

### Lowest cells with D = 0: pgdocket's own data (Kubernetes, CFPB)

| cell | yes | median disagreements | D = 0 | D = 5 | D = 10 | D = 15 | D = 20 | D = 30 |
|---|---|---|---|---|---|---|---|---|
| CFPB complaints (2,000), which product / Laya / credit reporting / 50 labels | 62.4 % | 12 | 93.5 % | 93.9 % | 95.8 % | 95.8 % | 96.5 % | 96.9 % |
| Kubernetes issues (500), which SIG / Laya / node / 50 labels | 33.4 % | 15 | 94.5 % | 94.5 % | 97.5 % | 96.8 % | 96.5 % | 97.0 % |
| CFPB complaints (2,000), which product / Laya / credit reporting / 100 labels | 62.4 % | 24 | 94.6 % | 94.6 % | 94.6 % | 94.8 % | 96.0 % | 95.7 % |
| CFPB complaints (2,000), which product / Jev / credit reporting / 50 labels | 62.4 % | 7 | 94.8 % | 95.8 % | 96.0 % | 96.9 % | 96.9 % | 96.9 % |
| CFPB complaints (2,000), which product / Laya / debt collection / 200 labels | 11.9 % | 41 | 95.2 % | 95.2 % | 95.2 % | 95.2 % | 95.2 % | 95.3 % |
| CFPB complaints (2,000), which product / Jev / debt collection / 200 labels | 11.9 % | 16 | 95.2 % | 95.2 % | 95.5 % | 96.8 % | 97.6 % | 97.7 % |
| CFPB complaints (2,000), which product / Laya / credit reporting / 200 labels | 62.4 % | 48 | 95.5 % | 95.5 % | 95.5 % | 95.5 % | 95.5 % | 95.5 % |
| CFPB complaints (2,000), which product / Laya / debt collection / 300 labels | 11.9 % | 61 | 95.5 % | 95.5 % | 95.5 % | 95.5 % | 95.5 % | 95.5 % |

## `estimate --by`: #30's rounds, with D = 0 and with the chosen floor

| query | labels, D = 0 | with the floor | groups held, D = 0 | with the floor | all reached, D = 0 | with the floor |
|---|---|---|---|---|---|---|
| region / debt collection / Jev / ± 5 | 596 | 633 | 99.2 % | 98.6 % | 100 % | 100 % |
| region / debt collection / Jev / ± 3 | 1393 | 1405 | 99.8 % | 100.0 % | 100 % | 100 % |
| region / debt collection / Laya / ± 5 | 676 | 678 | 98.0 % | 97.2 % | 100 % | 100 % |
| region / debt collection / Laya / ± 3 | 1498 | 1490 | 99.8 % | 99.8 % | 100 % | 100 % |
| region / credit card / Jev / ± 5 | 589 | 628 | 97.2 % | 99.2 % | 100 % | 100 % |
| region / credit card / Jev / ± 3 | 1203 | 1208 | 99.4 % | 99.4 % | 100 % | 100 % |
| region / credit card / Laya / ± 5 | 617 | 617 | 97.0 % | 98.8 % | 100 % | 100 % |
| region / credit card / Laya / ± 3 | 1243 | 1252 | 99.8 % | 100.0 % | 100 % | 100 % |
| region / mortgage / Jev / ± 5 | 591 | 639 | 99.4 % | 98.8 % | 100 % | 100 % |
| region / mortgage / Jev / ± 3 | 883 | 1160 | 99.6 % | 99.6 % | 100 % | 100 % |
| region / mortgage / Laya / ± 5 | 591 | 624 | 99.4 % | 99.2 % | 100 % | 100 % |
| region / mortgage / Laya / ± 3 | 944 | 1087 | 99.4 % | 98.6 % | 100 % | 100 % |
| region / student loan / Jev / ± 5 | 480 | 488 | 99.8 % | 99.8 % | 100 % | 100 % |
| region / student loan / Jev / ± 3 | 918 | 967 | 99.6 % | 99.6 % | 100 % | 100 % |
| region / student loan / Laya / ± 5 | 486 | 482 | 99.8 % | 100.0 % | 100 % | 100 % |
| region / student loan / Laya / ± 3 | 924 | 935 | 99.6 % | 99.4 % | 100 % | 100 % |
| year / debt collection / Jev / ± 5 | 935 | 946 | 99.3 % | 99.5 % | 100 % | 100 % |
| year / debt collection / Jev / ± 3 | 1283 | 1290 | 99.9 % | 99.8 % | 100 % | 100 % |
| year / debt collection / Laya / ± 5 | 951 | 945 | 99.6 % | 99.5 % | 100 % | 100 % |
| year / debt collection / Laya / ± 3 | 1332 | 1334 | 99.9 % | 99.7 % | 100 % | 100 % |
| year / credit card / Jev / ± 5 | 780 | 795 | 99.5 % | 99.0 % | 100 % | 100 % |
| year / credit card / Jev / ± 3 | 1157 | 1173 | 99.7 % | 99.8 % | 100 % | 100 % |
| year / credit card / Laya / ± 5 | 802 | 796 | 99.5 % | 99.4 % | 100 % | 100 % |
| year / credit card / Laya / ± 3 | 1224 | 1227 | 99.7 % | 99.5 % | 100 % | 100 % |
| year / mortgage / Jev / ± 5 | 812 | 847 | 99.7 % | 99.6 % | 100 % | 100 % |
| year / mortgage / Jev / ± 3 | 1152 | 1192 | 99.8 % | 99.6 % | 100 % | 100 % |
| year / mortgage / Laya / ± 5 | 807 | 814 | 99.6 % | 99.0 % | 100 % | 100 % |
| year / mortgage / Laya / ± 3 | 1139 | 1195 | 99.8 % | 99.9 % | 100 % | 100 % |
| year / student loan / Jev / ± 5 | 660 | 653 | 99.9 % | 99.9 % | 100 % | 100 % |
| year / student loan / Jev / ± 3 | 1058 | 1065 | 100.0 % | 100.0 % | 100 % | 100 % |
| year / student loan / Laya / ± 5 | 627 | 615 | 100.0 % | 99.8 % | 100 % | 100 % |
| year / student loan / Laya / ± 3 | 1072 | 1072 | 100.0 % | 99.9 % | 100 % | 100 % |
