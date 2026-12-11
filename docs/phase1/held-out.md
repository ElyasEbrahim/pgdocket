# The Kubernetes headline, held out

*2026-12-11 · issue #57 · data: the three stored Jev 1.13 checks ([Kubernetes triage](kubernetes-triage.md)) · evidence: [results/heldout](../../results/heldout/report.md) · no model calls*

The Kubernetes check found a cut at 0.769 that routed **90 % of issues with no person**, at precision ≥ 90 % with 95 % confidence, and 92.4 % observed. The cut and both figures come from the same 500 labels.

The guarantee itself doesn't need a held-out split. `precision_threshold` chooses the cut from score quantiles, which don't depend on the labels. It then tests them in a fixed order with Clopper–Pearson bounds, which is built to choose and certify on the same labels, for the table they were drawn from. The **share routed and the observed precision** are another matter: they were measured on the labels that chose the cut. This issue measures what a team would see on rows the cut wasn't fitted on.

## How

For each stored check (Kubernetes routing, Kubernetes feature requests, CFPB products):
1. Split the 500 labelled rows into two halves of 250 at random, 1,000 times.
2. Fit the cut on the first half, as `check` and `calibrate` fit it.
3. Measure the share accepted and its precision on the second half.

The rule, fixed in #57 before any split was run:
- **Headline:** it becomes the held-out median, with 10th–90th percentiles, fitted on 250 labels.
- **Precision claim:** it stands held out if the second halves' accepted rows, pooled over the splits where a cut was certified, are at least as precise as the target.

## Results

**Kubernetes routing, target 90 %:**

| | all 500 labels (today's headline) | held out: cut fitted on 250, measured on the other 250 |
| --- | --- | --- |
| issues routed with no person | 90.0 % | **79.4 %** median (71.6–89.6 %) |
| their precision | 92.4 % | **94.2 %** median (90.9–97.2 %); pooled 93.8 % |
| splits with a certified cut | – | 100 % |
| splits below 90 % on the second half | – | 3.2 % |

**The precision claim stands held out,** at every target in every check where a cut is certified today:

| check · target | all 500 | held out: share routed | held out: pooled precision | stands |
| --- | --- | --- | ---: | --- |
| Kubernetes routing · 95 % | 55.8 % at 98.9 % | 56.0 % (53.2–64.8 %) | 98.2 % | yes |
| Kubernetes routing · 90 % | 90.0 % at 92.4 % | 79.4 % (71.6–89.6 %) | 93.8 % | yes |
| Feature request · 85 % | 15.2 % at 93.4 % | 14.4 %, in 22 % of splits | 88.0 % | yes |
| Feature request · 80 % | 20.0 % at 88.0 % | 17.2 %, in 75 % of splits | 88.9 % | yes |
| CFPB product · 85 % | 70.2 % at 88.9 % | 54.0 % (48.8–73.2 %) | 89.1 % | yes |
| CFPB product · 80 % | 85.6 % at 83.6 % | 79.2 % (72.0–88.4 %) | 85.3 % | yes |

**What changes in the claims:**
1. **The headline is 79 %, not 90 %.** Held out, a cut fitted on 250 labels routed a median 79.4 % of issues, at 94.2 % precision. The drop comes mostly from having half the labels: with fewer labels, the bound is looser and the cut sits higher. In-sample optimism was small, +0.4 points of precision on the fitting half. The 90 % stays a fair estimate for a cut fitted on all 500 labels, but it was measured on those same labels, so the docs now give the held-out figure.
2. **Where a cut is certified only now and then, the halves that certify it are lucky.**
   - On CFPB, 90 % was certified in 4.3 % of splits, never on all 500. Held out, those cuts gave 88.2 %, below the target.
   - That is the 5 % error the guarantee allows, not a failure of it. But a cut that a team's labels barely certify deserves a second look: an audit (`pgdocket audit`) catches one that is wrong.
   - The feature request's 85 % target shows the same effect in milder form: +7.5 points of optimism, and 88.0 % held out, still above 85 %.
3. **Nothing in pgdocket changes.** `calibrate` already certifies on all the labels it is given. This round changes only how the result is reported.

## Limits

- Each half is 250 rows, so a single split's held-out precision is noisy. The medians and pooled figures matter more than any one split.
- One model and three tasks. Thresholds on DecideSQL's 18 deciders were checked at scale in [other deciders](deciders.md). There, misses were measured against every row of the cell, not a held-out half.

## Reproduce

```bash
docker compose run --rm --no-deps bench heldout      # reads results/check-*; about a minute
```
