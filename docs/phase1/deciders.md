# Guarantees on 18 other deciders: DecideSQL's recorded decisions

*2026-12-03 · issue #51 · data: DecideSQL at commit `96aaac7` (Hassanzadeh, Vu & Subramanian, 2026, arXiv:2612.00962; its study, arXiv:2612.00949) · evidence: [results/decidesql](../../results/decidesql/report.md) · no model calls*

*Update 2026-12-11 (#58):* a held-out decider (Jev on DecideSQL's texts and questions) and a third arm, DecideSQL given pgdocket's own labels, are in [a fair replay](fair-replay.md). pgdocket's guarantees held on the held-out decider; DecideSQL's rules still missed in 30–33 % of draws with the same labels.

pgdocket's guarantees had been measured on one decision model (Jev) and two datasets. DecideSQL, a semantic query engine on DuckDB, ships **1.0 million recorded decisions from 18 deciders** on three domains:
- **Deciders:** 3 decision models (pplx-decider, pplx-flash, elephant-1), 12 LLMs (8 open, 4 hosted), and 3 small NLI and zero-shot models.
- **Domains:** vehicle complaints, movie reviews and product reviews.

It also shows its own numbers next to every answer. They are computed from probabilities calibrated by a Platt map on 200 labels:
- the **expected precision** of an answer set, Σq/|A|;
- a **recall estimate**, Σ_A q / Σq;
- **count intervals**, Σq ± 1.96·√Σq(1−q).

Its report calls these numbers optimistic rather than guarantees: actual errors exceeded the expected ones by 1.33×, and count intervals held in 92 % of groups (§8.3).

Two questions, answered with no model call:
1. Do pgdocket's guarantees hold on deciders and data it has never seen?
2. Where DecideSQL's numbers miss, do pgdocket's hold, and at what cost?

## What was compared

**Cells.** A cell is a domain × question × decider × reference. There are **269 cells**:
- 139 on the data's own labels: the complaint form and NHTSA's component codes, the critic's verdict, the star rating;
- 130 on DecideSQL's strict text reference, written by a blind panel of LLM readers.

**Data handling.**
- The Movies and Products labels are not redistributed, so they were rebuilt from the sources DecideSQL names. Each source was checked by SHA-256, and every text against DecideSQL's SHA-1 key.
  - Movies: all 9,800 texts matched.
  - Products: 9,458 of 9,460 matched. Two were left out because the same text carries two star ratings.
- 311 refused decisions were left out.

**Draws.** Each cell got 500 draws. In each draw, both systems got 200 labels (DecideSQL's default), drawn as each is designed:

| | pgdocket | DecideSQL |
| --- | --- | --- |
| **Labels** | 200 rows at random (`label --sample`) | its stratified draw: 40 from each fifth of P(yes), weighted by inverse inclusion |
| **Accept as yes** | rows at or above the threshold `calibrate` certifies at 90 % precision, α = 0.05 (none if none is certified) | the largest answer set whose expected precision reads at least 90 %: what a user gets by moving its threshold until it reads 0.90 |
| **Dismiss as no** | rows below the recall threshold certified at 90 % recall (#21) | rows outside the smallest answer set whose recall estimate reads at least 90 % |
| **Count yes** | `estimate`: PPI++, or the betting interval below 10 labels each way, at 95 % | Σq ± 1.96·√Σq(1−q) |

**Whose code.**
- pgdocket's side calls the package itself: `calibration.fit`, and `estimate.ppi_share` and `betting.interval` combined as `docket.estimate()` combines them.
- DecideSQL's draw and Platt map were reimplemented from its `calibration.py`, since the study runs no downloaded code. A test checks that the fit solves the problem it states.

**What counts as a miss.**
- Accepted rows below 90 % precision.
- Dismissed rows holding more than 10 % of the yes rows.
- An interval that doesn't contain the count.

The rule was fixed in #51 before any decision was compared with any label.

## Results

| | pgdocket | DecideSQL's numbers |
| --- | --- | --- |
| Accept: draws that miss 90 % precision | **0.11 %** (worst cell 1.8 %) | **36.7 %** |
| Dismiss: draws that keep under 90 % of the yeses | **0.34 %** (worst cell 4.8 %) | **36.1 %** |
| Count: intervals that contain the count | **96.8 %** (one cell 91.0 %) | **23.0 %** |
| Rows accepted as yes, mean over cells | 14.6 % (71 % of achievable) | 20.0 % (98 %) |
| Rows dismissed as no | 9.7 % (15 % of achievable) | 63.3 % (97 %) |

*Achievable* is the most that any threshold on P(yes) could accept with precision of at least 90 %, or dismiss with recall of at least 90 %, in that cell. On average that is 20.5 % of rows accepted and 65.2 % dismissed.

**By the rule fixed in #51:**
1. **pgdocket's guarantees: not shown to hold, because of one cell.**
   - The precision and recall thresholds held everywhere. No cell missed significantly more than 5 % (one-sided exact binomial test at 0.05 / 269); the worst cells missed in 9 and 24 draws of 500.
   - The count intervals held in 96.8 % of draws on average (bar: 94 %). But in one cell they fell significantly below 95 %, to 91.0 %: Products, "positive", llama-4-maverick with 8 examples, on the text reference.

   So the rule allows no claim that pgdocket's guarantees hold on these deciders. The cause, examined below, is now in the docs.
2. **DecideSQL's numbers leave a gap.** Used as rules, its expected precision and recall estimate missed in over a third of draws, and its count intervals contained the count in under a quarter.
3. **The cost**, measured:
   - pgdocket accepted 71 % as many rows as some threshold could have, and dismissed 15 %.
   - DecideSQL's rules took nearly all of what was achievable, and more, which is how they missed.

### Every family, every domain, both references

| | cells | pgdocket accept misses | pgdocket dismiss misses | pgdocket count coverage | DecideSQL accept misses | DecideSQL dismiss misses | DecideSQL count coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| decision models | 63 | 0.1 % | 0.3 % | 97.2 % | 52.3 % | 51.5 % | 23.7 % |
| hosted LLMs | 56 | 0.1 % | 0.3 % | 97.1 % | 29.6 % | 30.6 % | 21.0 % |
| open LLMs | 108 | 0.1 % | 0.2 % | 96.5 % | 27.1 % | 23.5 % | 23.2 % |
| small models | 42 | 0.2 % | 0.8 % | 96.6 % | 47.6 % | 52.5 % | 23.7 % |
| vehicles | 165 | 0.0 % | 0.0 % | 98.2 % | 41.7 % | 40.6 % | 23.6 % |
| movies | 36 | 0.5 % | 1.7 % | 94.8 % | 31.1 % | 27.5 % | 21.8 % |
| products | 68 | 0.2 % | 0.4 % | 94.4 % | 27.6 % | 29.6 % | 22.2 % |
| data's labels | 139 | 0.1 % | 0.3 % | 96.8 % | 34.5 % | 43.1 % | 23.5 % |
| text reference | 130 | 0.1 % | 0.4 % | 96.8 % | 39.1 % | 28.6 % | 22.4 % |

## Where `estimate` fell short: the model's errors were rare and ran one way

The normal (PPI++) interval was used in 80,277 draws and held in 95.2 % of them. The betting interval was used in 54,223 and held in 99.3 %.

Coverage varied by cell, though. Ten cells that used the normal interval in every draw held in only 91.0–92.8 %. The failing cell shows why:
- llama-4-maverick's answers disagree with the text reference on 4.5 % of rows, and 94 % of those disagreements are false yeses.
- 200 labels therefore hold a median of 9 disagreements, and as few as 2.
- In draws with fewer than 9, the interval held in **82.1 %**; in draws with 9 or more, in 99.2 %.
- 43 of its 45 misses lay above the count. A few labels had shown too few of the model's false yeses to correct for them.

pgdocket's floor counts labelled rows with and without the answer (10 each way). This cell had about 150 and 50. The floor doesn't count the rows that drive PPI++'s correction: those where the model and the label disagree. When they are rare and run one way, the correction is a mean of a rare, skewed variable, and the normal interval's error bar is too short.

Five of the ten lowest cells share the failing cell's pattern:
- errors on 4.0–4.5 % of rows, 94–97 % of them false yeses;
- coverage of 82–91 % in draws with fewer disagreements than the median, against 94–99 % in the rest.

The other five have errors that are more frequent or run both ways. Their shortfall is smaller, and none is significant on its own.

**What changes.** The limit is now stated where the floor is documented: [counts](counts.md), [rare answers](rare-answers.md), and `estimate`'s docstring. Nothing in pgdocket's behaviour changed in this round. A floor on disagreements, with the betting interval below it, came in a round of its own, #52, with its rule fixed first. The usual interval now also needs 5 labelled disagreements. On these draws the cell then held in 95.0 %, and in 97.2 % on fresh ones ([rare answers](rare-answers.md#a-second-floor-disagreements-52)).

## What the guarantee costs

**Rare questions get no automation from 200 random labels.**
- pgdocket certified no precision threshold, in any draw, in 200 of the 269 cells:
  - all 165 Vehicles cells (yes on 1.1–10.5 % of complaints);
  - all 34 cells of Products' "negative" (12.8–13.0 %);
  - gliclass on Movies' text reference, where DecideSQL's expected-precision rule missed in every draw.
- The reason is that `precision_threshold` starts testing only where at least 58 labelled rows are accepted, twice the ⌈log 0.05 / log 0.9⌉ = 29 that the target needs even if every row is right. With 200 labels, that is the top 30 %, and a question answered yes on 13 % of rows can't be 90 % precise there.
- In those cells little could be automated anyway: 3.2 % of rows was achievable. DecideSQL's rule accepted 3.3 % and missed in 40.4 % of draws.
- **Built since (#53): labels drawn within the top band of the scores.** 200 labels drawn at random within the rows the model answers yes (and at least 200) are a random sample of every part of that band above a threshold, so the guarantee holds there.
  - On these 200 cells they certified a threshold in 41.6 % of draws and accepted 1.95 % of rows, 60 % of what any threshold could.
  - Misses averaged 0.10 %.
  - See [rare thresholds](rare-thresholds.md).

**Common questions.**
- In the 69 cells where pgdocket certified a threshold in some draw, it did so in 86.1 % of draws.
- It accepted 57.0 % of rows, against 70.7 % achievable (81 %) and 68.6 % for DecideSQL's rule.

**Dismissing is the expensive side.**
- The recall guarantee needs at least 29 labelled yeses, so it was certified in some draw of 129 cells only.
- There, pgdocket dismissed 20.3 % of rows against 56.1 % achievable.
- With every yes kept, 29 yeses can prove recall only up to 0.05^(1/29) = 0.90, so a threshold must keep nearly all of them.

## Reading DecideSQL's numbers fairly

- **DecideSQL makes no guarantee.** Its report presents these numbers as estimates and recommends showing them next to actual errors (§8.3). The gap measured here is between an estimate and a bound, not a defect of DecideSQL.
- **The misses are not only the boundary.** A rule that stops where an estimate reads exactly 0.90 would miss about half the time even if the probabilities were perfectly calibrated. But DecideSQL's misses go further:
  - 25.7 % of the times its rule accepted rows, they were below 85 % precision;
  - accepted rows averaged 87.0 %;
  - the rows it kept held 90.0 % of the yeses on average, and under 85 % in 18.3 % of the times it dismissed any.
- **These are whole-table counts.** The 92 % in DecideSQL's report concerned small groups of DecideBench's queries. Over a whole table, the error of a map fitted on 200 labels dominates, and Σq(1−q) doesn't include it. Misses fell evenly on both sides: 38.5 % too high, 38.5 % too low. Per-group counts were not compared: with 200 labels over 300–1,250 groups, most groups get no label, and pgdocket gives them no interval without labels drawn per group.
- **Each system drew labels as designed.** pgdocket uses 200 at random; DecideSQL stratifies by score, which gives rare questions their positives. That stratification is exactly what pgdocket lacks for rare questions.

## Limits

- One label budget (200), one target (90 %), one α (0.05).
- The guarantees are relative to the labels. The text reference is itself written by LLMs; both references were tested.
- The 269 cells share deciders and texts, so they are not independent. The per-cell test is Bonferroni-corrected and therefore conservative.
- `estimate` was run on the decider's own answers (yes when P(yes) ≥ 0.5), as before `calibrate`.

## Reproduce

The data stays out of the repository (`data/raw/` is git-ignored). Put it in `data/raw/decidesql/`:

```bash
D=data/raw/decidesql
mkdir -p $D/repo $D/sources/movies $D/sources/products
curl -sSfL https://codeload.github.com/decidesql/decide-sql/tar.gz/96aaac7bb991dbd15639b513da44ed26457a3f33 | tar -xz -C $D/repo --strip-components 1
curl -sSL -o $D/sources/movies/movie.zip "https://www.kaggle.com/api/v1/datasets/download/andrezaza/clapper-massive-rotten-tomatoes-movies-and-reviews?datasetVersionNumber=4"
curl -sSL https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/resolve/2b6d039ed471f2ba5fd2acb718bf33b0a7e5598e/raw/review_categories/Electronics.jsonl | head -n 250000 > $D/sources/products/electronics_head250k.jsonl
```

Then run the check and the study:

```bash
docker compose run --rm --no-deps bench decidesql --check     # checks every SHA-256 and text key, counts the cells
docker compose run --rm --no-deps bench decidesql             # 269 cells × 500 draws: about a minute and a half on 12 cores
```

The study runs no downloaded code. Draws are seeded per cell, so a second run gives the same numbers.
