# Guarantees on 18 other deciders: DecideSQL's recorded decisions (#51)

DecideSQL at commit 96aaac7, 269 cells, 500 draws each, 200 labels per draw and system. No model call. 1.2 minutes.

## The rule (issue #51)

1. **pgdocket's guarantees hold: no.**
   - Precision: misses average 0.11 % (bar 5.0 %); cells significantly above 5 %: 0.
   - Recall: misses average 0.34 % (bar 5.0 %); cells significantly above 5 %: 0.
   - Counts: intervals cover in 96.82 % of draws on average (bar 94 %); cells significantly below 95 %: 1.
2. **DecideSQL's numbers leave a gap: yes.**
   - Expected-precision rule: misses average 36.7 % (gap above 10 %).
   - Recall-estimate rule: misses average 36.1 % (gap above 10 %).
   - Count intervals: cover in 23.0 % of draws (gap below 90 %).
3. **The cost**, as rows accepted as yes or dismissed as no, averaged over the cells:

| | accepted | of achievable | dismissed | of achievable |
|---|---|---|---|---|
| achievable (any threshold meeting the target) | 20.5 % | 100 % | 65.2 % | 100 % |
| pgdocket | 14.6 % | 71 % | 9.7 % | 15 % |
| DecideSQL's rules | 20.0 % | 98 % | 63.3 % | 97 % |

## By domain

| | cells | pg precision miss | pg recall miss | pg count cover | DS precision miss | DS recall miss | DS count cover | pg accepts | DS accepts | achievable |
|---|---|---|---|---|---|---|---|---|---|---|
| movies | 36 | 0.5 % | 1.7 % | 94.8 % | 31.1 % | 27.5 % | 21.8 % | 38.5 % | 53.4 % | 56.3 % |
| products | 68 | 0.2 % | 0.4 % | 94.4 % | 27.6 % | 29.6 % | 22.2 % | 37.4 % | 44.7 % | 45.5 % |
| vehicles | 165 | 0.0 % | 0.0 % | 98.2 % | 41.7 % | 40.6 % | 23.6 % | 0.0 % | 2.6 % | 2.5 % |

## By decider family

| | cells | pg precision miss | pg recall miss | pg count cover | DS precision miss | DS recall miss | DS count cover | pg accepts | DS accepts | achievable |
|---|---|---|---|---|---|---|---|---|---|---|
| decision model | 63 | 0.1 % | 0.3 % | 97.2 % | 52.3 % | 51.5 % | 23.7 % | 12.0 % | 17.7 % | 17.6 % |
| hosted LLM | 56 | 0.1 % | 0.3 % | 97.1 % | 29.6 % | 30.6 % | 21.0 % | 17.5 % | 22.2 % | 23.2 % |
| open LLM | 108 | 0.1 % | 0.2 % | 96.5 % | 27.1 % | 23.5 % | 23.2 % | 16.2 % | 20.6 % | 21.3 % |
| small model | 42 | 0.2 % | 0.8 % | 96.6 % | 47.6 % | 52.5 % | 23.7 % | 10.5 % | 19.2 % | 19.5 % |

## By reference

| | cells | pg precision miss | pg recall miss | pg count cover | DS precision miss | DS recall miss | DS count cover | pg accepts | DS accepts | achievable |
|---|---|---|---|---|---|---|---|---|---|---|
| data | 139 | 0.1 % | 0.3 % | 96.8 % | 34.5 % | 43.1 % | 23.5 % | 16.6 % | 20.5 % | 20.8 % |
| text | 130 | 0.1 % | 0.4 % | 96.8 % | 39.1 % | 28.6 % | 22.4 % | 12.5 % | 19.6 % | 20.2 % |

## pgdocket's ten worst cells

| cell | rows | yes | precision miss | recall miss | count cover | count methods |
|---|---|---|---|---|---|---|
| products/positive/llama-4-maverick-8shot/text | 9460 | 74.3 % | 0.0 % | 0.0 % | 91.0 % | normal 500 |
| movies/positive/llama-3.1-405b-token/data | 9800 | 65.8 % | 0.2 % | 0.4 % | 91.8 % | normal 500 |
| movies/positive/nli-bart/text | 9800 | 50.9 % | 0.8 % | 1.8 % | 92.0 % | normal 500 |
| products/negative/pplx-flash/text | 9460 | 13.0 % | 0.0 % | 1.0 % | 92.2 % | normal 500 |
| products/negative/gpt-oss-120b/text | 9460 | 13.0 % | 0.0 % | 0.0 % | 92.4 % | normal 500 |
| products/positive/elephant-1/data | 9458 | 80.4 % | 0.8 % | 0.0 % | 92.6 % | normal 500 |
| vehicles/towed/gliclass/text | 5968 | 10.5 % | 0.0 % | 0.2 % | 92.8 % | betting 3, normal 497 |
| movies/positive/nli-bart/data | 9800 | 65.8 % | 1.8 % | 4.8 % | 92.8 % | normal 500 |
| products/negative/gpt-oss-120b-8shot/text | 9459 | 13.0 % | 0.0 % | 0.0 % | 92.8 % | normal 500 |
| products/negative/nli-bart/text | 9460 | 13.0 % | 0.0 % | 1.0 % | 92.8 % | normal 500 |

## Added after the results

These read the results; the rule doesn't use them, and they change no draw.

| | pgdocket | DecideSQL's rules |
|---|---|---|
| draws that accept rows as yes | 22.1 % | 80.0 % |
| ... of which miss 90 % | 0.5 % | 45.9 % |
| ... of which fall below 85 % | 0.0 % | 25.7 % |
| precision of accepted rows, mean | 96.0 % | 87.0 % |
| draws that dismiss rows as no | 29.0 % | 92.4 % |
| ... of which keep under 90 % of the yeses | 1.2 % | 39.0 % |
| ... of which keep under 85 % | 0.0 % | 18.3 % |
| recall kept, mean | 96.4 % | 90.0 % |
| count interval above the count | 1.7 % | 38.5 % |
| count interval below the count | 1.5 % | 38.5 % |
| no count interval | 0.0 % | 0.0 % |

pgdocket's count intervals by method (all draws): betting 99.3 % of 54,223 draws, normal 95.2 % of 80,277 draws.

pgdocket certified no precision threshold in 200 cells ({"vehicles": 165, "movies": 1, "products": 34}); the most common yes among them is 50.9 %. It certified one in some draw of 69 cells, the rarest yes among them 50.9 %.

### pgdocket's count intervals where they fell shortest

The ten cells with the lowest coverage among those whose every draw used the normal interval, on the same draws:

| cell | yes | rows where answer and label disagree | of them false yes | disagreements in 200 labels (min / median / max) | cover, below median | cover, at or above | too high / too low |
|---|---|---|---|---|---|---|---|
| products/positive/llama-4-maverick-8shot/text | 74.3 % | 4.5 % | 94 % | 2 / 9 / 20 | 82.1 % | 99.2 % | 43 / 2 |
| movies/positive/llama-3.1-405b-token/data | 65.8 % | 8.9 % | 17 % | 5 / 18 / 33 | 91.6 % | 92.0 % | 20 / 21 |
| movies/positive/nli-bart/text | 50.9 % | 17.4 % | 58 % | 19 / 35 / 53 | 92.7 % | 91.3 % | 22 / 18 |
| products/negative/pplx-flash/text | 13.0 % | 4.0 % | 95 % | 2 / 8 / 18 | 89.7 % | 94.1 % | 20 / 19 |
| products/negative/gpt-oss-120b/text | 13.0 % | 4.4 % | 97 % | 1 / 9 / 20 | 91.2 % | 93.6 % | 20 / 18 |
| products/positive/elephant-1/data | 80.4 % | 6.1 % | 20 % | 2 / 12 / 26 | 94.0 % | 91.6 % | 24 / 13 |
| movies/positive/nli-bart/data | 65.8 % | 19.0 % | 18 % | 21 / 38 / 53 | 92.5 % | 93.0 % | 20 / 16 |
| products/negative/gpt-oss-120b-8shot/text | 13.0 % | 4.4 % | 97 % | 1 / 8 / 21 | 88.1 % | 95.6 % | 20 / 16 |
| products/negative/nli-bart/text | 13.0 % | 20.3 % | 96 % | 25 / 40 / 62 | 92.1 % | 93.4 % | 12 / 24 |
| products/positive/llama-3.1-405b-token/text | 74.3 % | 4.1 % | 96 % | 1 / 8 / 16 | 86.3 % | 98.2 % | 32 / 4 |

## Data

- Sources: {"movies": {"items": 9800, "matched": 9800, "no review": 0, "text differs": 0}, "products": {"items": 9460, "matched": 9458, "labels disagree": 2, "no review": 0}}
- Refused decisions, left out: {"vehicles": 182, "movies": 55, "products": 74}
- Decisions without a label under the reference, left out: {"vehicles/data": 0, "vehicles/text": 0, "movies/data": 0, "movies/text": 0, "products/data": 68, "products/text": 0}
