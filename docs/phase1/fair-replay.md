# A fair replay: a held-out decider, and the same labels for both

*2026-12-11 · issue #58 · data: DecideSQL at commit `96aaac7` ([other deciders](deciders.md)), and Jev's answers to its questions · evidence: [results/fair-replay](../../results/fair-replay/report.md) · $0.46 of Jev calls, then no model calls*

[#51](deciders.md) compared pgdocket with DecideSQL on DecideSQL's 269 cells. Three things limited what it could claim:
1. **The data wasn't held out.** #52's floor on disagreements was chosen on those same cells. DecideSQL has published no new data since. Every recorded decision with a reference is already in a cell.
2. **The two systems got different labels.** pgdocket drew 200 at random; DecideSQL drew its stratified 200.
3. **The headline hid the abstentions.** "pgdocket's thresholds held everywhere" included 200 cells where it certified nothing and so accepted nothing.

## What was done

**A held-out decider.**
- Jev (jev-1.14.0) answered DecideSQL's own questions, worded as its `questions.json` words them, on every text DecideSQL's deciders answered:
  - 5,968 vehicle complaints × 9 questions;
  - 9,800 movie reviews × 1;
  - 9,448 product reviews × 2. Twelve product reviews couldn't be rebuilt from the source and were left out.
- Each text went in one request with all its questions, as DecideSQL asks its system-one deciders.
- That made 82,408 answers, none missing, for $0.46, at about 45 requests a second.
- Jev is not among DecideSQL's 18 deciders, so these answers are new: no choice in pgdocket was made on them. Earlier choices did use Jev's answers on other data (CFPB complaints, Kubernetes issues), so what is held out is the answers, not the model.
- Its 21 cells were built exactly as #51 built cells.
- Only keys and P(yes) are stored ([results/fair-replay/jev](../../results/fair-replay/jev/)).

**Three arms, 500 draws per cell:**
- **pgdocket** as built today: 200 labels at random, `calibrate` at 90 % precision and recall, and `estimate` with both floors.
- **DecideSQL as designed** (#51): its stratified 200 labels, Platt map, expected-precision and recall-estimate rules, and its count interval.
- **DecideSQL, same labels:** its map fitted on the very 200 random labels pgdocket drew in that draw, with the same rules.

The pgdocket and DecideSQL-as-designed arms reuse #51's seeds, so on the 269 cells they repeat #51's draws. The rule was fixed in #58 before any Jev decision was compared with a label.

## The held-out verdict

On Jev's 21 cells, pgdocket's guarantees **hold**, by the rule fixed in #58:

| guarantee | mean | worst cell | cells significantly off |
| --- | ---: | ---: | ---: |
| precision ≥ 90 %: draws that miss | 0.0 % | 0.2 % | 0 |
| recall ≥ 90 %: draws that miss | 0.2 % | 1.8 % | 0 |
| counts: intervals that contain the count | 97.5 % | 93.4 % | 0 |

## Same data, both systems

| scope | arm | rows accepted (of achievable) | accept misses: mean · worst cell | count coverage: mean · worst cell |
| --- | --- | ---: | ---: | ---: |
| 269 cells | pgdocket | 14.6 % (71 %) | 0.1 % · 1.8 % | 97.3 % · 91.8 % |
| | DecideSQL as designed | 20.0 % (98 %) | 36.7 % · 100 % | 23.0 % · 0.2 % |
| | DecideSQL, same labels | 19.8 % (96 %) | 30.1 % · 100 % | 26.1 % · 5.2 % |
| Jev, held out (21 cells) | pgdocket | 11.8 % (67 %) | 0.0 % · 0.2 % | 97.5 % · 93.4 % |
| | DecideSQL as designed | 17.6 % (100 %) | 49.1 % · 71.4 % | 25.6 % · 13.4 % |
| | DecideSQL, same labels | 16.9 % (97 %) | 33.1 % · 60.8 % | 31.2 % · 22.6 % |

**The labels were not the cause.** Given pgdocket's own random labels, DecideSQL's rules still missed 90 % precision in 30 % of draws on the 269 cells, and 33 % on Jev's. Its count intervals contained the count in about a quarter. Random labels narrowed its misses, from 36.7 % to 30.1 % and from 49.1 % to 33.1 %, but left them far above 5 %. The gap is in the rule, not the labels: DecideSQL stops where an estimate reads the target, while pgdocket stops where a bound clears it.

## What the 269-cell result means

| scope | arm | rows accepted (of achievable) | accept misses: mean · worst | rows dismissed (of achievable) |
| --- | --- | ---: | ---: | ---: |
| 200 rare cells | pgdocket | 0.0 % (0 %) | 0.0 % · 0.0 % | 3.4 % (4 %) |
| | DecideSQL as designed | 3.3 % (102 %) | 40.4 % · 100 % | 73.6 % (97 %) |
| 69 common cells | pgdocket | 57.0 % (81 %) | 0.4 % · 1.8 % | 28.2 % (81 %) |
| | DecideSQL as designed | 68.6 % (97 %) | 26.0 % · 73.2 % | 33.6 % (97 %) |
| Jev, 4 common cells | pgdocket | 61.7 % (85 %) | 0.1 % · 0.2 % | 29.3 % (80 %) |
| | DecideSQL as designed | 72.8 % (100 %) | 43.3 % · 49.2 % | 36.3 % (100 %) |

- **On rare questions, pgdocket held by abstaining.** In the 200 cells answered yes on 13 % of rows or fewer, 200 random labels certified no threshold. So pgdocket accepted nothing, and its 0.0 % misses there say nothing about its thresholds. 17 of Jev's 21 cells are the same.
  - Little was at stake: any threshold could reach 3.2 % of rows on average.
  - DecideSQL accepted that much and missed in 40 % of draws.
  - pgdocket's answer to rare questions is labels drawn within the top band (#53) or the review queue (#55). On these cells they certified a threshold in 42 % and 27 % of draws, accepting about 60 % of what was reachable, with misses at 0.1 % or less ([rare thresholds](rare-thresholds.md), [review queue](review-queue.md)).
- **On common questions, both systems accept, and the comparison is direct.**
  - pgdocket accepted 81–85 % of what any threshold could, at misses of 0.4 % or less (worst cell 1.8 %).
  - DecideSQL accepted 97–100 % and missed in 26–43 % of draws.
  - That gap of 15–16 points of what was reachable is the price of the guarantee.
- **Dismissing stays the expensive side for pgdocket:** 81 % of what is reachable on common questions, and 4 % on rare ones. The recall guarantee needs at least 29 labelled yeses.

## Limits

- **One held-out set of answers and 21 cells,** 17 of them rare. The model behind them, Jev, is the one pgdocket was first measured on. Its four common cells are the held-out test of thresholds that actually accept rows.
- **Same texts and labels.** Jev's decisions are new, but the rows and references are the ones #52 saw through other deciders. New texts with new labels would be a stronger hold-out. Check 5 of the plan, a run on non-public data, is that test.
- **DecideSQL's code was reimplemented, not run,** as in #51. A test checks that the reimplementation repeats #51's draws exactly.

## Reproduce

```bash
docker compose run --rm --no-deps bench decidejev --yes     # Jev's answers: about $0.46, 10 minutes (stored already)
docker compose run --rm --no-deps bench fairreplay          # the replay: about 6 minutes, no model calls
```
