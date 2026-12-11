# Free labels from the review queue (#55)

DecideSQL's cells, 500 draws per cell and set: the table is a random half of the cell, 200 labels at random from it, then the review band labelled and about 100 audit labels. 90 % precision at α = 0.05. No model calls. 3.4 minutes.

## The rule

| arm | selection: misses (cells significantly above 5 %) | confirmation | valid | rows accepted |
| --- | --- | --- | --- | ---: |
| P | 0.11 % (0) | 0.11 % (0) | yes | 14.62 % |
| R | 0.09 % (0) | 0.09 % (0) | yes | 14.82 % |
| S | 0.02 % (0) | 0.03 % (0) | yes | 16.38 % |

**Decision:** build S.

## All cells, both sets

| arm / scope | misses | draws certified | rows accepted |
| --- | ---: | ---: | ---: |
| P/cell | 0.11 % | 22.1 % | 14.62 % |
| P/table | 0.11 % | 22.1 % | 14.62 % |
| P/coming | 0.13 % | 22.1 % | 14.62 % |
| R/cell | 0.09 % | 21.9 % | 14.82 % |
| R/table | 0.09 % | 21.9 % | 14.82 % |
| R/coming | 0.13 % | 21.9 % | 14.82 % |
| S/cell | 0.03 % | 43.6 % | 16.38 % |
| S/table | 0.00 % | 43.6 % | 16.38 % |
| S/coming | 0.68 % | 43.6 % | 16.38 % |

Labels per draw: 200 at random; extra (audit for S, at random for R) 22.1; reviewed in the band (free) 2363. Stage 1 certified a threshold in 22.1 % of draws. Any threshold could accept 20.54 % of rows.

## The 200 cells where 200 labels at random certified nothing in #51

| arm / scope | misses | draws certified | rows accepted |
| --- | ---: | ---: | ---: |
| P/cell | 0.00 % | 0.0 % | 0.00 % |
| P/table | 0.00 % | 0.0 % | 0.00 % |
| P/coming | 0.00 % | 0.0 % | 0.00 % |
| R/cell | 0.00 % | 0.0 % | 0.00 % |
| R/table | 0.00 % | 0.0 % | 0.00 % |
| R/coming | 0.00 % | 0.0 % | 0.00 % |
| S/cell | 0.03 % | 26.5 % | 1.96 % |
| S/table | 0.00 % | 26.5 % | 1.96 % |
| S/coming | 0.67 % | 26.5 % | 1.96 % |

Labels per draw: 200 at random; extra (audit for S, at random for R) 0.0; reviewed in the band (free) 2938. Stage 1 certified a threshold in 0.0 % of draws. Any threshold could accept 3.23 % of rows.

## The other 69 cells

| arm / scope | misses | draws certified | rows accepted |
| --- | ---: | ---: | ---: |
| P/cell | 0.41 % | 86.1 % | 56.99 % |
| P/table | 0.41 % | 86.1 % | 56.99 % |
| P/coming | 0.51 % | 86.1 % | 56.99 % |
| R/cell | 0.35 % | 85.4 % | 57.76 % |
| R/table | 0.36 % | 85.4 % | 57.76 % |
| R/coming | 0.51 % | 85.4 % | 57.77 % |
| S/cell | 0.03 % | 93.1 % | 58.18 % |
| S/table | 0.01 % | 93.1 % | 58.18 % |
| S/coming | 0.70 % | 93.1 % | 58.18 % |

Labels per draw: 200 at random; extra (audit for S, at random for R) 86.2; reviewed in the band (free) 694. Stage 1 certified a threshold in 86.1 % of draws. Any threshold could accept 70.71 % of rows.

## Domain: vehicles

| arm / scope | misses | draws certified | rows accepted |
| --- | ---: | ---: | ---: |
| P/cell | 0.00 % | 0.0 % | 0.00 % |
| P/table | 0.00 % | 0.0 % | 0.00 % |
| P/coming | 0.00 % | 0.0 % | 0.00 % |
| R/cell | 0.00 % | 0.0 % | 0.00 % |
| R/table | 0.00 % | 0.0 % | 0.00 % |
| R/coming | 0.00 % | 0.0 % | 0.00 % |
| S/cell | 0.02 % | 19.9 % | 1.36 % |
| S/table | 0.00 % | 19.9 % | 1.36 % |
| S/coming | 0.44 % | 19.9 % | 1.36 % |

Labels per draw: 200 at random; extra (audit for S, at random for R) 0.0; reviewed in the band (free) 2771. Stage 1 certified a threshold in 0.0 % of draws. Any threshold could accept 2.45 % of rows.

## Domain: movies

| arm / scope | misses | draws certified | rows accepted |
| --- | ---: | ---: | ---: |
| P/cell | 0.48 % | 73.6 % | 38.48 % |
| P/table | 0.51 % | 73.6 % | 38.48 % |
| P/coming | 0.61 % | 73.6 % | 38.48 % |
| R/cell | 0.43 % | 72.7 % | 39.26 % |
| R/table | 0.46 % | 72.7 % | 39.26 % |
| R/coming | 0.67 % | 72.7 % | 39.26 % |
| S/cell | 0.07 % | 86.9 % | 44.14 % |
| S/table | 0.03 % | 86.9 % | 44.13 % |
| S/coming | 1.31 % | 86.9 % | 44.14 % |

Labels per draw: 200 at random; extra (audit for S, at random for R) 73.6; reviewed in the band (free) 1250. Stage 1 certified a threshold in 73.6 % of draws. Any threshold could accept 56.32 % of rows.

## Domain: products

| arm / scope | misses | draws certified | rows accepted |
| --- | ---: | ---: | ---: |
| P/cell | 0.16 % | 48.5 % | 37.46 % |
| P/table | 0.15 % | 48.5 % | 37.46 % |
| P/coming | 0.19 % | 48.5 % | 37.45 % |
| R/cell | 0.13 % | 48.2 % | 37.83 % |
| R/table | 0.12 % | 48.2 % | 37.83 % |
| R/coming | 0.16 % | 48.2 % | 37.83 % |
| S/cell | 0.03 % | 78.0 % | 38.13 % |
| S/table | 0.00 % | 78.0 % | 38.13 % |
| S/coming | 0.92 % | 78.0 % | 38.13 % |

Labels per draw: 200 at random; extra (audit for S, at random for R) 48.5; reviewed in the band (free) 1961. Stage 1 certified a threshold in 48.5 % of draws. Any threshold could accept 45.49 % of rows.
