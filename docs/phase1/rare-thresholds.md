# Thresholds for rare answers: labels drawn within the top band

*2026-12-04 · issue #53 · data: DecideSQL's recorded decisions ([other deciders](deciders.md)) · evidence: [results/score-band](../../results/score-band/report.md) · no model calls*

`calibrate` certifies a threshold only where its labels can prove the target. `precision_threshold` starts testing where at least 58 labelled rows are accepted: twice the 29 a 90 % target needs at α = 0.05, even with every row right. With 200 labels drawn at random, that is the top 30 % of rows. So an answer on a few percent of rows never gets a threshold.
- In #51, 200 labels at random certified no threshold in 200 of the 269 cells of DecideSQL's decisions.
- Those were every question answered yes on 13 % of rows or fewer.
- On average there, some threshold could have accepted 3.2 % of rows at 90 % precision.

## What pgdocket does

**Draw the labels where the threshold will be.** The guarantee rests on one property: the labelled rows above a threshold must be a random sample of all the rows above it. Labels drawn at random **within the top band** of the model's scores keep that property for every threshold inside the band. So `precision_threshold`'s guarantee holds there unchanged, with no new statistics.

```bash
pgdocket label NAME --band --sample 200 --out band.csv       # blind: key, how it was drawn, the text, an empty label
pgdocket label NAME --csv band.csv --positive yes             # after labelling it by hand
pgdocket calibrate NAME
```

`calibrate` then says where the threshold came from: the share of judged rows `auto` accepts, at the target, "from the N labels in the top band (P(yes) ≥ cut), M of them yes".

- **The band** is set from the scores alone, before any label: the top K rows of the active version by P(yes), with K = max(N, the rows the model answers yes), and every row tied with the K-th included. The first draw for a version sets it; later draws continue it, so labels drawn in rounds stay one random sample of one band.
- **Labels drawn at random count too, when their rows lie in the band.** They are a random sample of it as well, and so is the union of the two samples. A band draw skips them.
- **Other labels don't count.** Stratified, hand-picked and audit labels are not random samples of the band. Their rows stay in the draw, and a row drawn keeps its own kind of label and is recorded as in the band too.
- **Only the threshold uses them**, for the version whose scores set the band.
  - The calibrated confidence, the calibration error, the recall threshold, estimates, drift checks and audits keep to labels drawn at random. `calibrate` still needs 30 of those.
  - `--from-column COL` instead of `--out` copies band labels from a column, as `--sample` does at random.
  - Migration 018 adds the kind `band` and two columns, `band_version` and `band_cut`, to `docket.label`.
- **A new version's scores differ.** `promote` recalibrates it on its labels drawn at random, and says so when the old threshold came from a band. Draw a band for the new version.

## How the band was chosen

`jevbench scoreband` compared four ways of spending 200 labels on DecideSQL's 269 cells, with 500 draws each on #51's draws and on fresh ones. The rule was fixed in #53 before any band was drawn:
- **Valid:** misses (accepted rows below 90 % precision) average at most 5 %, and no cell is significantly above 5 %, on both sets of draws.
- **Value:** the rows accepted on the 200 cells where labels at random certified nothing.
- **Decision:** build the valid band that accepts the most there, if it reaches half of what any threshold could (1.6 % of rows).

| labels | misses (worst cell) | rare cells: draws certified | rows accepted | of achievable | other 69 cells: rows accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| 200 at random | 0.11 % (1.8 %) | 0 % | 0.00 % | 0 % | 57.0 % |
| **within the band, K = max(200, yes rows)** | **0.10 % (2.0 %)** | **41.6 %** | **1.95 %** | **60 %** | **57.2 %** |
| within the band, K = max(200, 2 × yes rows) | 0.17 % (2.0 %) | 23.8 % | 1.07 % | 33 % | 56.4 % |
| within the band, K = max(200, 4 × yes rows) | 0.12 % (2.2 %) | 0.1 % | 0.01 % | 0 % | 56.6 % |

On fresh draws, misses averaged 0.09–0.17 %, and no cell was significantly above 5 % for any arm. With labels at random, #51's draws gave #51's thresholds in all 269 cells.

- **By domain.**
  - Vehicle complaints (165 cells): a threshold was certified in 43 % of draws, accepting 1.68 % of complaints, against 2.45 % achievable.
  - Products' "negative" (34 cells): 35 % of draws, 3.35 % of reviews against 7.09 %.
  - The one rare Movies cell, whose achievable share is 0.24 % of reviews: none.
- **A wider band is worse.** Twice or four times the rows the model answers yes spreads the 200 labels over rows that are mostly no. The top 30 % of the labels, where testing starts, then falls short of 90 %.
- **Where the band fails.** 57 % of the vehicle draws certified nothing, every time because the first test fell short: the band's top rows weren't precise enough to prove 90 % with 58 labels. An answer whose rows above 90 % precision are fewer than 58 can never be certified, as with any labels: on a 6,000-row table, that is anything under about 1 % of rows.
- **Nothing lost on common questions.** There the band is close to all the rows the model answers yes. It accepted 57.2 % of rows against 57.0 %, certified a threshold in 93.5 % of draws against 86.1 %, and missed in 0.13 % against 0.44 %.

## How this relates to other work

- **SUPG** (Kang et al., 2020) meets precision and recall targets for proxy-based selection by importance sampling: labels drawn in proportion to the square root of the proxy's score. **BARGAIN** (Zeighami, Shankar & Parameswaran, 2026) samples adaptively for tighter guarantees in LLM-powered processing. Both reweight their samples, and pgdocket's band needs no weights. It draws uniformly within one band, so Clopper–Pearson stays exact, at the cost of thresholds outside the band.
- **Labels stratified by answer** were tested in #23 for choice decisions, and certified fewer answers than labels at random: the small answers were the inaccurate ones. The band is for a yes/no decision's yes, where the rows the model scores highest are where a threshold can be.

## Limits

- **A yes/no decision's yes only.** The recall threshold needs labelled yeses below it, everywhere in the range, and keeps to labels drawn at random. Choice decisions with `--per-answer` don't draw bands.
- **One band per version, set by the first draw.** Draw it with the number of labels you mean to label. A later draw continues it, up to the rows it holds.
- **The rows the band held when it was drawn.** Like labels drawn at random, the guarantee covers the rows the labels were drawn from; rows added later are covered only as far as they are like those.
- **Still needs 30 labels drawn at random,** for the calibrated confidence the view shows.

## Reproduce

```bash
docker compose run --rm --no-deps bench scoreband      # needs DecideSQL's data in data/raw/decidesql (see other deciders)
```
