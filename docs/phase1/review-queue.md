# Thresholds from the review queue

*2026-12-11 · issue #55 · data: DecideSQL's recorded decisions ([other deciders](deciders.md)) · evidence: [results/review-queue](../../results/review-queue/report.md) · no model calls*

A decision in use produces labels that `calibrate` used to leave out:
- **Review labels.** People review the rows between the recall threshold and the precision threshold: the view doesn't decide them. Operations pays for those labels anyway.
- **Audit labels.** An audit labels rows `auto` accepted.

Each on its own is a biased sample: one band of scores, or only the accepted rows. Together, drawn as one queue under one calibration, they are a stratified sample with known probabilities: every row of the review band, and a random sample of the accepted rows. That allows an exact bound, with no weight on any single row. Single-row weights broke coverage in October's test (#18), where rows with a tiny chance of being labelled carried huge weights.

## What pgdocket does

```bash
pgdocket calibrate NAME --recall-target 0.9                     # the bands, from labels drawn at random
pgdocket label NAME --review-queue --out queue.csv               # the review band, and 100 accepted rows at random
pgdocket label NAME --csv queue.csv --positive yes               # after labelling it, blind
pgdocket calibrate NAME --recall-target 0.9 --with-review        # the threshold from the queue
```

**The queue.** `label --review-queue` writes every row of the active version's review band, and `--audit N` rows (100 by default) drawn at random among the rows the threshold accepts. It writes them blind: no AI answer. It records what the bound needs: the band's edges, the candidate thresholds, and how many accepted rows are at or above each (migration 019, `docket.review_queue` and `docket.review`).
- Rows whose labels could have set the bands are left out: labels drawn at random, whole columns, hand-picked labels and labels drawn in a band (#53). Earlier review and audit labels are kept, so drawing the queue again keeps what people have already reviewed.
- `--from-column COL --positive VALUE` copies the queue's labels from a column instead, such as the one where operations records its reviews.
- One queue per version; drawing again replaces it.

**The bound.** For a candidate threshold t, the rows at or above it fall into two parts:
- the band's rows at or above t, every one labelled;
- the accepted rows, audited at random.

The lower bound on precision combines each part's Clopper–Pearson bound at α/2, weighted by the part's rows at or above t; a part with no rows gives the other all of α. A row of the queue with no label counts as wrong, so a band reviewed only in part certifies less, never more.

Candidates are the score quantiles accepting 1 %, 2 %, … of the queue's table. They are tested in `calibrate`'s fixed sequence from the fewest rows accepted down, stopping at the first failure, and testing starts once 58 labelled rows are at or above the candidate. They never go below the band's lower edge: there, rows answered no automatically, which nobody labelled, would be accepted too.

**What `calibrate --with-review` changes.** Only the yes threshold, for that version. The labels drawn at random still give the recall threshold and the calibrated confidence. They also give the bands the queue was drawn under, and `calibrate` refuses a queue drawn under other bands: use the same options, or draw the queue again. Estimates, drift checks and audits keep to labels drawn at random. `promote` says when the old threshold came from a review queue.

## How it was chosen

`jevbench reviewqueue` replayed it on DecideSQL's 269 cells, with 500 draws per cell on each of two sets, and no model calls:
1. Half of the cell's rows, drawn at random, are the table now; the other half are the rows to come.
2. **Stage 1, as today:** 200 labels at random from the table. `calibrate` at 90 % precision and recall gives the bands.
3. **Operations:** every other row of the table in the review band is labelled, plus about 100 audit labels among the accepted rows.
4. **The arms:**
   - **P:** stage 1's threshold.
   - **R:** 200 labels plus as many more at random as the audit drew: the same extra labels, spent as before.
   - **S:** the bound above.

A miss is a draw where the whole cell's rows at or above the threshold are below 90 % precision. The rule was fixed in #55 before any arm ran: S is built if it is valid on both sets (misses averaging at most 5 %, no cell significantly above 5 %) and accepts at least a tenth more rows than R.

| arm | misses, selection / confirmation (cells significantly above 5 %) | rows accepted | draws with a threshold |
| --- | ---: | ---: | ---: |
| P: 200 labels at random | 0.11 % / 0.11 % (0) | 14.62 % | 22.1 % |
| R: plus the same extra labels at random | 0.09 % / 0.09 % (0) | 14.82 % | 21.9 % |
| **S: review and audit labels** | **0.02 % / 0.03 % (0)** | **16.38 %** | **43.6 %** |

S accepted 1.105 times what R did, so it is built. On the rows to come alone, its misses averaged 0.68 %, against 0.13 % for P and R: it sits closer to the target, still far inside it.

- **Rare questions gain the most.** On the 200 cells where 200 labels at random certified no threshold in #51, there are no accepted rows to audit, and the band runs to the top. S certified a threshold in 26.5 % of draws, accepting 1.96 % of rows: 61 % of what any threshold could, with no extra label. Labels drawn within the top band (#53) reached the same with 200 extra.
- **Common questions gain a little.** On the other 69 cells, S accepted 58.2 % of rows against R's 57.8 % and P's 57.0 %, and certified a threshold in 93.1 % of draws against 85–86 %. The audit drew 86 labels a draw there.
- **By domain.**
  - Movie reviews: 44.1 % of rows against R's 39.3 % (any threshold could accept 56.3 %).
  - Product reviews: 38.1 % against 37.8 %.
  - Vehicle complaints, all rare: 1.36 % against nothing (2.45 % achievable).
- **The review band is large.** People labelled 694 rows a draw on the common questions, and 2,938 on the rare ones, where nothing is automatic. Those are labels operations pays for anyway; the comparison with R counts only the extra ones.

**A bug found before the full run.** In a two-draw trial, S missed in a third of the draws on the common questions. Below the band's lower edge, the code accepted rows answered no automatically, which nobody had labelled. The bound in #55 covers only the band and the audited accepted rows, so the code now stops there. The full run came after the fix.

## How this relates to other work

- **Auditing LLM judges from positive and unlabelled outputs** (Zhang et al., 2026) estimates a judge's quality from human-verified positives; it certifies no threshold.
- **Adaptive human auditing** (AAELI: Gao et al., 2026) estimates a mean of human labels from audits chosen adaptively, with a floor on the audit probability. Here the probabilities are fixed by the strata (the band reviewed in full, a random sample of the accepted rows), and the bound is on a threshold's precision.
- **Labels drawn within the top band** (#53) spend extra labels where a rare threshold will be. The review queue uses labels operations has already paid for.

## Limits

- **The yes threshold only.** The recall threshold and counts keep to labels drawn at random.
- **Review labels are taken as given.** People who see the model's answer may lean towards it. The CSV is blind, but labels copied from operations' own column may not be.
- **The table when the queue was drawn.** Like any labels, the queue covers the rows it was drawn from. #54 found thresholds holding when a table grew by new clusters.
- **The weights are row counts,** of the table when the queue was drawn; no label enters them.

## Reproduce

```bash
docker compose run --rm --no-deps bench reviewqueue      # needs DecideSQL's data in data/raw/decidesql (see other deciders); a few minutes
```
