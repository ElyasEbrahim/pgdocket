# Thresholds for rare answers from labels drawn within the top score band (#53)

DecideSQL's 269 cells, 500 draws per arm and set, 200 labels per draw, 90 % precision at α = 0.05. No API calls. 0.8 minutes.

**Checked first.** Labels at random on #51's draws give #51's thresholds in 269 of 269 cells.

## The rule (issue #53)

Value is on the 200 cells where labels at random certified nothing in #51; there some threshold could accept 3.23 % of rows on average, and the bar is half of that.

| arm | misses, #51's draws (worst cell) | fresh draws (worst cell) | cells significantly above 5 % | valid | rare cells: draws certified | rows accepted | of achievable |
|---|---|---|---|---|---|---|---|
| U | 0.11 % (1.8 %) | 0.09 % (1.4 %) | 0 | yes | 0.0 % | 0.00 % | 0 % |
| B1 | 0.10 % (2.0 %) | 0.10 % (2.8 %) | 0 | yes | 41.6 % | 1.95 % | 60 % |
| B2 | 0.17 % (2.0 %) | 0.17 % (1.6 %) | 0 | yes | 23.8 % | 1.07 % | 33 % |
| B4 | 0.12 % (2.2 %) | 0.11 % (1.6 %) | 0 | yes | 0.1 % | 0.01 % | 0 % |

**Outcome:** B1 is built.

## By domain (#51's draws)

| cells | arm | draws certified | rows accepted | achievable | misses | none: too few rows | none: precision short |
|---|---|---|---|---|---|---|---|
| rare: vehicles (165) | U | 0.0 % | 0.00 % | 2.45 % | 0.00 % | 0.0 % | 100.0 % |
| rare: vehicles (165) | B1 | 43.1 % | 1.68 % | 2.45 % | 0.03 % | 0.0 % | 56.9 % |
| rare: vehicles (165) | B2 | 27.1 % | 1.11 % | 2.45 % | 0.06 % | 0.0 % | 72.9 % |
| rare: vehicles (165) | B4 | 0.1 % | 0.01 % | 2.45 % | 0.00 % | 0.0 % | 99.9 % |
| rare: movies (1) | U | 0.0 % | 0.00 % | 0.24 % | 0.00 % | 0.0 % | 100.0 % |
| rare: movies (1) | B1 | 0.0 % | 0.00 % | 0.24 % | 0.00 % | 0.0 % | 100.0 % |
| rare: movies (1) | B2 | 0.0 % | 0.00 % | 0.24 % | 0.00 % | 0.0 % | 100.0 % |
| rare: movies (1) | B4 | 0.0 % | 0.00 % | 0.24 % | 0.00 % | 0.0 % | 100.0 % |
| rare: products (34) | U | 0.0 % | 0.00 % | 7.09 % | 0.00 % | 0.0 % | 100.0 % |
| rare: products (34) | B1 | 35.5 % | 3.35 % | 7.09 % | 0.37 % | 0.0 % | 64.5 % |
| rare: products (34) | B2 | 8.5 % | 0.91 % | 7.09 % | 0.25 % | 0.0 % | 91.5 % |
| rare: products (34) | B4 | 0.0 % | 0.00 % | 7.09 % | 0.00 % | 0.0 % | 100.0 % |
| the other cells (69) | U | 86.1 % | 56.97 % | 70.71 % | 0.44 % | 0.0 % | 13.9 % |
| the other cells (69) | B1 | 93.5 % | 57.23 % | 70.71 % | 0.13 % | 0.0 % | 6.5 % |
| the other cells (69) | B2 | 86.9 % | 56.40 % | 70.71 % | 0.38 % | 0.0 % | 13.1 % |
| the other cells (69) | B4 | 86.2 % | 56.59 % | 70.71 % | 0.45 % | 0.0 % | 13.8 % |
