# When a table grows by new clusters

*2026-12-11 · issue #54 · data: DecideSQL's recorded decisions ([other deciders](deciders.md)) · evidence: [results/clusters](../../results/clusters/report.md) · no model calls*

`calibrate` and `estimate` assume that the labelled rows are a random sample of the rows they are applied to; `precision_threshold`'s docstring says so. But a label drawn with `pgdocket label --sample N` stays `random` for good, and tables grow. When the new rows come from new clusters (a new customer's tickets, a new product's reviews, a new vehicle's complaints), the old labels are a random sample of the old clusters only, and rows in one cluster share answers and errors.

Two recent papers found guarantees that broke this way:
- **Certified Selective Automation** (Gan et al., 2026). A certificate that counted correlated trajectories as independent exceeded its error budget in up to 17.5 % of task resamples, against a promised 5 %.
- **Cluster-Robust PPI** (Broska & Howes, 2026). Standard PPI++ intervals covered below 60 % in a clustered application.

## What we found

**Thresholds held.** On the grown table, the precision and recall thresholds missed in 0.18–0.20 % and 0.43–0.45 % of draws on the two sets, with no cell significantly above 5 %. On the new rows alone they missed in 0.27–0.28 % and 0.57–0.60 %. Their margin is wide: `calibrate` starts testing only at 58 labelled rows, with exact bounds in a fixed sequence, and that absorbs what the new clusters change.

**Counts didn't.** `estimate`'s intervals held in 95.7 % of draws on average. But 38 and 36 of the 269 cells were significantly below 95 % on the two sets, 31 of them on both. On the table at labelling time they held in 98.0 %, with no cell significantly short, so growth is what broke them.

| domain | cells | the table at labelling time | the grown table | cells significantly below 95 % (both sets) |
| --- | ---: | ---: | ---: | --- |
| movie reviews | 36 | 96.5 % | 88.4 % | 30 and 26 |
| product reviews | 68 | 96.8 % | 94.7 % | none |
| vehicle complaints | 165 | 98.9 % | 97.7 % | 8 and 10: towed, brakes, steering |

The worst cell held in 75–78 %. An interval's correction is the model's errors on the labelled rows. Each model errs differently from one film to the next, so errors on the old movies don't tell how it does on the new ones.

**Cluster-Robust PPI++ mended the movies, but not every cell.** With its standard errors (CR), intervals held in 97.1 % of draws, and in 98.6 % on movie reviews, at 58 % more width there. But 6 and 7 cells were still significantly short, nearly all `towed` on vehicle complaints, worst at 84–86 %. There the yes rows crowd into a few vehicles. The paper notes its standard error has no small-sample correction, and few large clusters are where that tells.

By the rule fixed in #54 before any decision was compared with a label by cluster:
- **Thresholds:** pgdocket passes, so nothing is built.
- **Counts:** pgdocket fails, and CR isn't valid either. Examined, not built.

## What to do

**After a table grows by new clusters, draw labels from it again before trusting `estimate` on it.** `pgdocket label NAME --from-column COL --sample N` takes the first N rows in a fixed random order of keys (by md5 of the key and the seed). Run again with the same seed and N in proportion to the grown table, it takes the first N rows of the same order over every row: a random sample of the grown table.

Thresholds need no new labels for this. Drift checks still watch the answers and scores of the new rows, and audits the rows `auto` accepts.

## The test

DecideSQL's data has natural clusters, and its texts carry them. These counts come from ids alone.

| domain | rows | clusters | largest cluster | the largest tenth of clusters hold |
| --- | ---: | ---: | ---: | ---: |
| vehicle complaints | 5,968 | 300 vehicles | 848 | 68 % of rows |
| movie reviews | 9,800 | 500 movies | 347 | 66 % |
| product reviews | 9,460 | 1,250 products | 452 | 44 % |

`jevbench clusters` replays the growth on the 269 cells of #51 (domain × question × model × reference), with 500 draws per cell on each of two sets:
1. The cell's clusters arrive in random order. The table at labelling time holds the first clusters, up to and including the one that brings it to a quarter of the cell's rows.
2. 200 labels at random from that table, as `pgdocket label --sample 200` draws them.
3. The table grows to every row of the cell, and the thresholds and counts from those labels are judged there.

**The cluster-aware arms,** for the parts that might fail:
- **DE (thresholds):** each Clopper–Pearson bound on Korn and Graubard's (1998) effective sample size. That is the rows tested over the design effect from the cluster-robust variance, at most the rows tested, with their degrees-of-freedom adjustment. It was valid, and kept 24.0 % of rows automatic against pgdocket's 24.9 %. That is the price of the extra caution; since the thresholds held, it isn't needed.
- **CB (thresholds):** each bound the 5th percentile of 800 cluster-bootstrap replicates (TaskBoot, tested in `calibrate`'s fixed sequence). It wasn't valid: recall thresholds missed in 16.7 % of draws. When every labelled yes row is kept, every replicate shows 100 % recall, so the bound certifies from a handful of them. In 56 % of draws CB claimed a recall threshold from fewer than the 29 labelled yes rows Clopper–Pearson needs. This diagnostic was added after a four-draw trial and is not part of the rule. A percentile bootstrap needs a floor that pgdocket's exact bounds have built in.
- **CR (counts):** Cluster-Robust PPI++, as above.

**Reported, not part of the rule.**
- **Growth from half the rows.** Thresholds held. Counts held in 96.7 %, with 4 cells significantly short; CR in 97.7 %, with none.
- **Growth in date order,** which mixes new clusters with drift. Thresholds held (one recall cell significantly above 5 %). Counts held in 93.1 %, with 37 cells significantly short and movie reviews at 71.9 %; CR in 95.6 %, with 26 cells short.
- **Other clusters,** for the split and the arms.
  - The critic, the reviewer and the complaint's state: pgdocket's counts held, with no cell significantly short.
  - The vehicle's make: 12 cells short (6 `towed`, 3 `airbags`, 3 `brakes`).
  - CR did worse than pgdocket on the 80 makes and the 55 states (30 and 31 cells short). Few, large clusters are where its normal quantile falls short.

## How this relates to other work

- **Certified Selective Automation** found a certificate that counted correlated trajectories as independent exceeding its error budget in 17.5 % of task resamples. Its labels were the trajectories of the tasks it had. pgdocket's thresholds, from rows labelled at random with exact bounds in a fixed sequence, held when the table grew by whole new clusters. Its fix, TaskBoot, didn't carry over to pgdocket's recall thresholds without a floor.
- **Cluster-Robust PPI** found standard PPI++ below 60 % in its application, and its fix reaching 95 %. Here pgdocket's counts fell short too, on movie reviews (88 %), and the fix mended them. But it falls short where a few clusters hold the yes rows, as its authors warn of small samples.

## Limits

- **New clusters of the same kind.** The clusters arrived in random order. New kinds of rows are drift, which `pgdocket drift` watches; in date order, counts fell further short.
- **Whole clusters.** A cluster's rows arrived together. Real clusters grow over time, so a table usually holds part of most clusters, which is easier.
- **One kind of data.** DecideSQL's three domains, 18 models and two references, with 200 labels.
- **Products.** 76 reviews whose text appears under two products went to the product holding more of the domain's reviews. That gives the 1,250 products DecideSQL's builder kept.

## Reproduce

```bash
docker compose run --rm --no-deps bench clusters      # needs DecideSQL's data in data/raw/decidesql (see other deciders); about 2.5 hours on 12 cores
```
