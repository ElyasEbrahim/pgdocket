# A fair replay: a held-out decider, the same labels (#58)

500 draws per cell, 200 labels per draw, targets 90.0 %; Jev (jev-1.14) on DecideSQL's texts and questions as the held-out decider, 21 cells. 6.0 minutes, no model calls.

## The rule (#58): pgdocket's guarantees on Jev's cells

- precision: misses 0.0 % on average, worst cell 0.2 %; cells significantly above 5 %: 0 → **holds**
- recall: misses 0.2 % on average, worst cell 1.8 %; cells significantly above 5 %: 0 → **holds**
- counts: coverage 97.5 % on average, worst cell 93.4 %; cells significantly below 95 %: 0 → **holds**

**The guarantees hold on the held-out decider.**

## Every arm, every scope

| scope | arm | rows accepted (of achievable) | accept misses: mean · worst cell · cells > 5 % | rows dismissed (of achievable) | dismiss misses: mean · worst · > 5 % | count coverage: mean · worst · cells < 95 % |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 269 cells (269) | pgdocket | 14.6 % (71.1 %) | 0.1 % · 1.8 % · 0 | 9.7 % (14.9 %) | 0.3 % · 4.8 % · 0 | 97.3 % · 91.8 % · 0 |
| 269 cells (269) | DecideSQL as designed | 20.0 % (97.6 %) | 36.7 % · 100.0 % · 207 | 63.3 % (97.2 %) | 36.1 % · 100.0 % · 196 | 23.0 % · 0.2 % · 269 |
| 269 cells (269) | DecideSQL, same labels | 19.8 % (96.2 %) | 30.1 % · 100.0 % · 194 | 62.0 % (95.1 %) | 30.1 % · 100.0 % · 184 | 26.1 % · 5.2 % · 268 |
| 200 rare (200) | pgdocket | 0.0 % (0.0 %) | 0.0 % · 0.0 % · 0 | 3.4 % (4.4 %) | 0.1 % · 3.2 % · 0 | 98.1 % · 92.8 % · 0 |
| 200 rare (200) | DecideSQL as designed | 3.3 % (102.3 %) | 40.4 % · 100.0 % · 167 | 73.6 % (97.3 %) | 39.8 % · 100.0 % · 157 | 23.3 % · 0.2 % · 200 |
| 200 rare (200) | DecideSQL, same labels | 3.0 % (93.1 %) | 32.1 % · 100.0 % · 154 | 71.8 % (95.0 %) | 32.6 % · 100.0 % · 144 | 27.3 % · 5.2 % · 199 |
| 69 common (69) | pgdocket | 57.0 % (80.6 %) | 0.4 % · 1.8 % · 0 | 28.2 % (80.8 %) | 0.9 % · 4.8 % · 0 | 95.0 % · 91.8 % · 0 |
| 69 common (69) | DecideSQL as designed | 68.6 % (97.0 %) | 26.0 % · 73.2 % · 40 | 33.6 % (96.5 %) | 25.2 % · 68.8 % · 41 | 22.0 % · 16.8 % · 69 |
| 69 common (69) | DecideSQL, same labels | 68.3 % (96.7 %) | 24.3 % · 74.8 % · 40 | 33.5 % (96.0 %) | 23.1 % · 67.6 % · 40 | 22.6 % · 18.4 % · 69 |
| Jev, held out (21) | pgdocket | 11.8 % (67.1 %) | 0.0 % · 0.2 % · 0 | 7.9 % (9.7 %) | 0.2 % · 1.8 % · 0 | 97.5 % · 93.4 % · 0 |
| Jev, held out (21) | DecideSQL as designed | 17.6 % (100.2 %) | 49.1 % · 71.4 % · 20 | 74.6 % (91.0 %) | 43.6 % · 70.6 % · 20 | 25.6 % · 13.4 % · 21 |
| Jev, held out (21) | DecideSQL, same labels | 16.9 % (96.6 %) | 33.1 % · 60.8 % · 18 | 70.6 % (86.1 %) | 24.5 % · 61.8 % · 15 | 31.2 % · 22.6 % · 21 |
| Jev, rare (17) | pgdocket | 0.0 % (0.0 %) | 0.0 % · 0.0 % · 0 | 2.9 % (3.1 %) | 0.1 % · 0.6 % · 0 | 97.9 % · 93.4 % · 0 |
| Jev, rare (17) | DecideSQL as designed | 4.6 % (101.0 %) | 50.4 % · 71.4 % · 16 | 83.6 % (90.2 %) | 45.8 % · 70.6 % · 16 | 26.3 % · 13.4 % · 17 |
| Jev, rare (17) | DecideSQL, same labels | 3.9 % (86.6 %) | 31.8 % · 60.8 % · 14 | 78.9 % (85.0 %) | 25.9 % · 61.8 % · 12 | 32.8 % · 24.6 % · 17 |
| Jev, common (4) | pgdocket | 61.7 % (84.7 %) | 0.1 % · 0.2 % · 0 | 29.3 % (80.4 %) | 0.9 % · 1.8 % · 0 | 95.5 % · 94.2 % · 0 |
| Jev, common (4) | DecideSQL as designed | 72.8 % (100.0 %) | 43.3 % · 49.2 % · 4 | 36.3 % (99.6 %) | 34.1 % · 46.0 % · 4 | 22.9 % · 22.0 % · 4 |
| Jev, common (4) | DecideSQL, same labels | 72.3 % (99.3 %) | 38.9 % · 47.6 % · 4 | 35.6 % (97.6 %) | 18.4 % · 27.4 % · 3 | 24.3 % · 22.6 % · 4 |

## Jev's cells

| cell | rows | yes | achievable accept | pgdocket accepts · misses | DecideSQL accepts · misses | same labels accepts · misses | coverage: pgdocket · DecideSQL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vehicles/airbags/data | 5,968 | 449 | 7.6 % | 0.0 % · 0.0 % | 7.6 % · 60.2 % | 7.3 % · 45.2 % | 98.0 % · 26.6 % |
| vehicles/brakes/data | 5,968 | 573 | 6.1 % | 0.0 % · 0.0 % | 6.6 % · 63.6 % | 6.0 % · 53.8 % | 95.8 % · 26.0 % |
| vehicles/crash/data | 5,968 | 252 | 3.8 % | 0.0 % · 0.0 % | 3.2 % · 50.8 % | 3.0 % · 49.2 % | 98.4 % · 23.6 % |
| vehicles/crash/text | 5,968 | 249 | 4.4 % | 0.0 % · 0.0 % | 4.5 % · 51.6 % | 4.2 % · 33.2 % | 99.4 % · 21.6 % |
| vehicles/fire/data | 5,968 | 108 | 1.7 % | 0.0 % · 0.0 % | 1.7 % · 41.8 % | 1.4 % · 14.8 % | 100.0 % · 13.4 % |
| vehicles/fire/text | 5,968 | 86 | 1.6 % | 0.0 % · 0.0 % | 1.6 % · 30.0 % | 1.2 % · 12.8 % | 100.0 % · 72.2 % |
| vehicles/injury/data | 5,968 | 169 | 1.8 % | 0.0 % · 0.0 % | 2.2 % · 71.4 % | 1.9 % · 60.8 % | 97.8 % · 17.4 % |
| vehicles/injury/text | 5,968 | 143 | 2.5 % | 0.0 % · 0.0 % | 2.5 % · 63.6 % | 2.1 % · 37.2 % | 100.0 % · 23.0 % |
| vehicles/medical/data | 5,968 | 114 | 1.4 % | 0.0 % · 0.0 % | 1.5 % · 68.6 % | 1.1 % · 48.6 % | 99.8 % · 22.2 % |
| vehicles/medical/text | 5,968 | 63 | 1.0 % | 0.0 % · 0.0 % | 1.1 % · 63.8 % | 0.5 % · 25.0 % | 99.8 % · 23.4 % |
| vehicles/police/data | 5,968 | 174 | 1.4 % | 0.0 % · 0.0 % | 1.7 % · 68.2 % | 1.3 % · 59.2 % | 98.8 % · 23.4 % |
| vehicles/police/text | 5,968 | 115 | 2.1 % | 0.0 % · 0.0 % | 2.1 % · 22.8 % | 1.7 % · 2.6 % | 99.8 % · 25.4 % |
| vehicles/steering/data | 5,968 | 508 | 7.9 % | 0.0 % · 0.0 % | 7.9 % · 47.8 % | 7.6 % · 45.6 % | 96.8 % · 22.8 % |
| vehicles/towed/data | 5,968 | 422 | 0.0 % | 0.0 % · 0.0 % | 0.0 % · 1.0 % | 0.0 % · 0.2 % | 97.2 % · 26.6 % |
| vehicles/towed/text | 5,968 | 628 | 11.6 % | 0.0 % · 0.0 % | 11.6 % · 52.6 % | 11.4 % · 25.6 % | 95.8 % · 35.2 % |
| movies/positive/data | 9,800 | 6,453 | 69.8 % | 59.1 % · 0.2 % | 69.9 % · 49.2 % | 69.4 % · 40.8 % | 95.8 % · 23.0 % |
| movies/positive/text | 9,800 | 4,988 | 51.1 % | 29.9 % · 0.0 % | 50.6 % · 37.4 % | 48.9 % · 22.4 % | 94.8 % · 23.2 % |
| products/negative/data | 9,446 | 1,210 | 9.0 % | 0.0 % · 0.0 % | 8.7 % · 46.6 % | 6.1 % · 18.6 % | 93.4 % · 21.4 % |
| products/negative/text | 9,448 | 1,226 | 12.9 % | 0.0 % · 0.0 % | 12.8 % · 52.6 % | 9.6 % · 7.4 % | 94.0 % · 22.6 % |
| products/positive/data | 9,446 | 7,589 | 88.1 % | 82.0 % · 0.0 % | 88.4 % · 39.8 % | 88.5 % · 44.8 % | 94.2 % · 23.6 % |
| products/positive/text | 9,448 | 7,015 | 82.3 % | 75.8 % · 0.0 % | 82.4 % · 46.8 % | 82.3 % · 47.6 % | 97.4 % · 22.0 % |
