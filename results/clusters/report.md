# Guarantees when a table grows by new clusters (#54)

DecideSQL's 269 cells, 500 draws per cell and set, 200 labels drawn from the table at labelling time (a quarter of the rows, whole clusters in random order), 90 % targets at α = 0.05. No model calls. 140.9 minutes.

## The rule

| part | PG on the grown table, selection | confirmation | decision |
| --- | --- | --- | --- |
| thresholds | precision 0.18 % (0 cells significantly above 5 %), recall 0.43 % (0) | precision 0.20 % (0 cells significantly above 5 %), recall 0.45 % (0) | PG passes: nothing to build |
| counts | coverage 95.7 % (38 cells significantly below 95 %) | coverage 95.7 % (36 cells significantly below 95 %) | examined, not built: CR is not valid |

**The arms on the grown table** (both sets):

| arm | selection | confirmation | valid | kept, or mean width |
| --- | --- | --- | --- | --- |
| DE | precision 0.12 % (0 cells significantly above 5 %), recall 0.34 % (0) | precision 0.13 % (0 cells significantly above 5 %), recall 0.33 % (0) | yes | 24.0 % of rows (PG 24.9 %) |
| CB | precision 0.32 % (0 cells significantly above 5 %), recall 16.69 % (154) | precision 0.35 % (0 cells significantly above 5 %), recall 16.70 % (162) | no | 64.6 % of rows (PG 24.9 %) |
| CR | coverage 97.1 % (6 cells significantly below 95 %) | coverage 97.1 % (7 cells significantly below 95 %) | no | 7.6 % of rows (PG 6.9 %) |

**Recall thresholds claimed from fewer labelled yes rows than Clopper–Pearson needs (29),** per draw, averaged over the cells (selection; a diagnostic added after a four-draw trial, not part of the rule): PG 0.00 %, DE 0.00 %, CB 55.81 %.

## Selection

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.18 % | 0.43 % | 24.9 % | 95.7 % | 6.9 % |
| PG/table | 0.11 % | 0.30 % | 24.9 % | 98.0 % | 6.8 % |
| PG/new | 0.27 % | 0.60 % | 24.9 % | – | – |
| DE/grown | 0.12 % | 0.34 % | 24.0 % | – | – |
| DE/table | 0.08 % | 0.24 % | 24.0 % | – | – |
| DE/new | 0.19 % | 0.47 % | 24.0 % | – | – |
| CB/grown | 0.32 % | 16.69 % | 64.6 % | – | – |
| CB/table | 0.24 % | 14.63 % | 64.5 % | – | – |
| CB/new | 0.44 % | 17.28 % | 64.6 % | – | – |
| CR/grown | – | – | – | 97.1 % | 7.6 % |

**By domain:**

*vehicles*

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.00 % | 0.05 % | 1.3 % | 97.7 % | 6.6 % |
| PG/table | 0.00 % | 0.02 % | 1.2 % | 98.9 % | 6.3 % |
| PG/new | 0.00 % | 0.09 % | 1.4 % | – | – |
| DE/grown | 0.00 % | 0.03 % | 0.7 % | – | – |
| DE/table | 0.00 % | 0.01 % | 0.6 % | – | – |
| DE/new | 0.00 % | 0.04 % | 0.7 % | – | – |
| CB/grown | 0.00 % | 24.69 % | 54.1 % | – | – |
| CB/table | 0.00 % | 21.71 % | 53.9 % | – | – |
| CB/new | 0.00 % | 25.31 % | 54.2 % | – | – |
| CR/grown | – | – | – | 97.6 % | 6.7 % |

*movies*

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.97 % | 2.11 % | 72.7 % | 88.4 % | 8.8 % |
| PG/table | 0.51 % | 1.39 % | 72.9 % | 96.5 % | 9.1 % |
| PG/new | 1.57 % | 3.09 % | 72.6 % | – | – |
| DE/grown | 0.61 % | 1.59 % | 69.7 % | – | – |
| DE/table | 0.33 % | 1.05 % | 69.9 % | – | – |
| DE/new | 1.06 % | 2.42 % | 69.6 % | – | – |
| CB/grown | 1.62 % | 3.81 % | 78.5 % | – | – |
| CB/table | 1.15 % | 3.21 % | 78.6 % | – | – |
| CB/new | 2.43 % | 5.02 % | 78.4 % | – | – |
| CR/grown | – | – | – | 98.6 % | 13.9 % |

*products*

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.20 % | 0.47 % | 56.9 % | 94.7 % | 6.5 % |
| PG/table | 0.16 % | 0.39 % | 56.8 % | 96.8 % | 6.9 % |
| PG/new | 0.22 % | 0.53 % | 56.9 % | – | – |
| DE/grown | 0.17 % | 0.44 % | 56.4 % | – | – |
| DE/table | 0.14 % | 0.36 % | 56.4 % | – | – |
| DE/new | 0.19 % | 0.49 % | 56.4 % | – | – |
| CB/grown | 0.40 % | 4.07 % | 82.6 % | – | – |
| CB/table | 0.36 % | 3.47 % | 82.6 % | – | – |
| CB/new | 0.45 % | 4.27 % | 82.6 % | – | – |
| CR/grown | – | – | – | 94.9 % | 6.6 % |

## Confirmation

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.20 % | 0.45 % | 24.9 % | 95.7 % | 6.9 % |
| PG/table | 0.12 % | 0.30 % | 24.8 % | 98.0 % | 6.8 % |
| PG/new | 0.28 % | 0.57 % | 24.9 % | – | – |
| DE/grown | 0.13 % | 0.33 % | 23.9 % | – | – |
| DE/table | 0.08 % | 0.23 % | 23.9 % | – | – |
| DE/new | 0.18 % | 0.43 % | 23.9 % | – | – |
| CB/grown | 0.35 % | 16.70 % | 64.7 % | – | – |
| CB/table | 0.25 % | 14.68 % | 64.5 % | – | – |
| CB/new | 0.46 % | 17.20 % | 64.7 % | – | – |
| CR/grown | – | – | – | 97.1 % | 7.7 % |

## Growth from half the rows

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.13 % | 0.37 % | 24.5 % | 96.7 % | 6.9 % |
| PG/table | 0.11 % | 0.34 % | 24.5 % | 97.6 % | 6.8 % |
| PG/new | 0.25 % | 0.55 % | 24.5 % | – | – |
| DE/grown | 0.10 % | 0.32 % | 24.0 % | – | – |
| DE/table | 0.09 % | 0.28 % | 24.0 % | – | – |
| DE/new | 0.19 % | 0.48 % | 24.0 % | – | – |
| CB/grown | 0.30 % | 17.40 % | 65.9 % | – | – |
| CB/table | 0.28 % | 16.58 % | 65.9 % | – | – |
| CB/new | 0.49 % | 18.03 % | 65.9 % | – | – |
| CR/grown | – | – | – | 97.7 % | 7.7 % |

## Growth in date order (mixes new clusters with drift)

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.09 % | 0.31 % | 22.4 % | 93.1 % | 6.9 % |
| PG/table | 0.11 % | 0.31 % | 22.8 % | 98.1 % | 6.8 % |
| PG/new | 0.09 % | 0.32 % | 22.3 % | – | – |
| DE/grown | 0.07 % | 0.25 % | 21.9 % | – | – |
| DE/table | 0.09 % | 0.27 % | 22.3 % | – | – |
| DE/new | 0.07 % | 0.26 % | 21.8 % | – | – |
| CB/grown | 0.23 % | 15.38 % | 64.2 % | – | – |
| CB/table | 0.32 % | 14.84 % | 64.3 % | – | – |
| CB/new | 0.24 % | 14.86 % | 64.2 % | – | – |
| CR/grown | – | – | – | 95.6 % | 7.7 % |

## Other clusters (selection draws, split and arms by that clustering)

*vehicles/make* (165 cells)

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.00 % | 0.04 % | 1.5 % | 97.3 % | 6.5 % |
| PG/table | 0.00 % | 0.03 % | 1.2 % | 98.8 % | 6.3 % |
| PG/new | 0.00 % | 0.07 % | 1.6 % | – | – |
| DE/grown | 0.00 % | 0.00 % | 0.2 % | – | – |
| DE/table | 0.00 % | 0.00 % | 0.2 % | – | – |
| DE/new | 0.00 % | 0.00 % | 0.2 % | – | – |
| CB/grown | 0.00 % | 21.00 % | 47.6 % | – | – |
| CB/table | 0.00 % | 19.02 % | 45.5 % | – | – |
| CB/new | 0.00 % | 21.60 % | 48.6 % | – | – |
| CR/grown | – | – | – | 95.9 % | 6.6 % |

*vehicles/state* (165 cells)

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.00 % | 0.01 % | 0.4 % | 98.6 % | 6.6 % |
| PG/table | 0.00 % | 0.00 % | 0.4 % | 98.8 % | 6.3 % |
| PG/new | 0.00 % | 0.02 % | 0.4 % | – | – |
| DE/grown | 0.00 % | 0.00 % | 0.0 % | – | – |
| DE/table | 0.00 % | 0.00 % | 0.0 % | – | – |
| DE/new | 0.00 % | 0.00 % | 0.0 % | – | – |
| CB/grown | 0.00 % | 25.64 % | 55.9 % | – | – |
| CB/table | 0.00 % | 22.63 % | 55.9 % | – | – |
| CB/new | 0.00 % | 26.25 % | 56.0 % | – | – |
| CR/grown | – | – | – | 96.4 % | 6.4 % |

*movies/critic* (36 cells)

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.54 % | 1.70 % | 73.7 % | 95.0 % | 8.8 % |
| PG/table | 0.49 % | 1.34 % | 73.7 % | 96.6 % | 9.2 % |
| PG/new | 0.67 % | 1.91 % | 73.7 % | – | – |
| DE/grown | 0.52 % | 1.66 % | 73.1 % | – | – |
| DE/table | 0.48 % | 1.34 % | 73.1 % | – | – |
| DE/new | 0.64 % | 1.86 % | 73.1 % | – | – |
| CB/grown | 1.60 % | 3.40 % | 80.8 % | – | – |
| CB/table | 1.63 % | 3.09 % | 80.7 % | – | – |
| CB/new | 1.92 % | 3.75 % | 80.8 % | – | – |
| CR/grown | – | – | – | 95.2 % | 8.9 % |

*products/user* (68 cells)

| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |
| --- | ---: | ---: | ---: | ---: | ---: |
| PG/grown | 0.15 % | 0.39 % | 56.4 % | 95.2 % | 6.6 % |
| PG/table | 0.13 % | 0.33 % | 56.4 % | 96.6 % | 6.9 % |
| PG/new | 0.19 % | 0.42 % | 56.4 % | – | – |
| DE/grown | 0.15 % | 0.39 % | 56.4 % | – | – |
| DE/table | 0.13 % | 0.32 % | 56.4 % | – | – |
| DE/new | 0.19 % | 0.42 % | 56.4 % | – | – |
| CB/grown | 0.34 % | 3.91 % | 82.6 % | – | – |
| CB/table | 0.32 % | 3.35 % | 82.6 % | – | – |
| CB/new | 0.38 % | 4.08 % | 82.6 % | – | – |
| CR/grown | – | – | – | 95.5 % | 6.5 % |


## Data

```
{
 "decidesql": {
  "sources": {
   "movies": {
    "items": 9800,
    "matched": 9800,
    "no review": 0,
    "text differs": 0
   },
   "products": {
    "items": 9460,
    "matched": 9458,
    "labels disagree": 2,
    "no review": 0
   }
  },
  "refused": {
   "vehicles": 182,
   "movies": 55,
   "products": 74
  },
  "unlabelled": {
   "vehicles/data": 0,
   "vehicles/text": 0,
   "movies/data": 0,
   "movies/text": 0,
   "products/data": 68,
   "products/text": 0
  }
 },
 "clusters": {
  "vehicles": {},
  "movies": {
   "items": 9800,
   "matched": 9800
  },
  "products": {
   "items": 9460,
   "no line": 0,
   "several products": 76
  }
 },
 "clusters_per_cell": {
  "vehicles": [
   300
  ],
  "movies": [
   499,
   500
  ],
  "products": [
   1250
  ]
 }
}
```
