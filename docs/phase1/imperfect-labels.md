# Guarantees with imperfect labels

*2026-12-11 · issue #56 · data: DecideSQL's two references ([other deciders](deciders.md)) · evidence: [results/imperfect-labels](../../results/imperfect-labels/report.md) · no model calls*

[ADR 0003](../adr/0003-human-labels-are-the-oracle.md) makes people's labels the oracle: a threshold is certified against the labels it was given. But labels can be imperfect. A team may hold a free label on every row (a form field, a status, a rating) that only roughly says what the decision asks, and careful labels on a few.

DecideSQL's data has both, on the same rows:
- **The data's own labels:** complaint-form fields, critics' fresh-or-rotten verdicts, and star ratings. They come with the data, free.
- **The strict text reference:** what the text says. Two LLMs from different vendors read each text, and a third settles their disagreements. Here it plays the careful labeller.

| question | pairs (question × model) | the two agree | yes by the data | yes by the text | data's yes that the text calls yes |
| --- | ---: | ---: | ---: | ---: | ---: |
| movie reviews: positive | 18 | 84.1 % | 65.8 % | 50.9 % | 76.6 % |
| product reviews: positive | 17 | 93.0 % | 80.4 % | 74.3 % | 91.9 % |
| product reviews: negative | 17 | 96.1 % | 12.8 % | 13.0 % | 85.2 % |
| vehicle complaints (6 questions) | 78 | 93.2–99.6 % | 1.8–7.1 % | 1.1–10.5 % | 48.9–84.1 % |

## What we found

**A threshold holds against the labels it was certified on, not against better ones.** Certified on 200 free labels (F), thresholds fell short of 90 % precision by the careful labels in 15.7–15.8 % of draws. On both sets, 34 of the 130 pairs were significantly above 5 %: every movie pair, and 16 of the 17 for products' "positive".

| question | misses, careful labels (P) | misses, free labels (F) | rows accepted, P | rows accepted, F | any threshold could accept |
| --- | ---: | ---: | ---: | ---: | ---: |
| movie reviews: positive | 0.54 % | 84.3 % | 23.5 % | 53.5 % | 45.8 % |
| product reviews: positive | 0.30 % | 31.1 % | 70.5 % | 79.1 % | 80.9 % |

On movie reviews, F's thresholds accepted more rows than any threshold could at 90 % precision by the text. The critics' verdict says yes on 15 points more of the reviews than the text does, so precision measured against it is inflated.

The failure follows the direction of the disagreement:
- **Free labels that say yes more often than the careful ones inflate precision.** That is the case here.
- **The other way round inflates recall.** With the data's labels careful and the text reference free, F's precision missed in none of the draws, but its recall threshold missed in 15.1 % of them.
- **Counts suffer the same way.** `estimate` on 200 free labels held the careful count in 64.1 % of draws, against 97.4 % with careful labels. It held in none on movie reviews, 6.4 % on products' "positive" and 37.7 % on vehicles' "towed".

By the rule fixed in #56, F fails, so the docs now say it: a guarantee is against the labels you give, so label what the decision means.

**A free proxy didn't make careful labels go further.** The remedy (PP) let the free label play the model's answer in `estimate`'s interval: PPI++ above its floors and betting below them, for the share of careful yeses above each candidate threshold.
- With 200 careful labels it was valid (misses 0.16–0.19 %) but accepted 11.7 % of rows against 12.5 % with careful labels alone: 0.94 times.
- With 100 careful labels it accepted 7.5 %.

So it was examined, not built.

**Why the proxy hardly helps.** Near a 90 % threshold the labelled rows are mostly yes. PPI++ needs 10 labelled rows each way and 5 where the proxy and the label disagree (#52), which those rows rarely hold, so the interval falls back on betting. Betting fits the proxy's slope λ before each label, with half a disagreement each way. Until the first labelled "no", λ is 0 whatever the proxy, and that first run of yeses sets the lower end. Even a perfect proxy gave the same bound as noise in our tests.

Counts gained nothing either. With the free labels in place of the model's answers, intervals held in 96.7 % of draws and were as wide as with the model's answers (7.0 % of rows against 6.9 %).

## The test

`jevbench imperfect` ran 130 pairs of question and model whose rows carry both labels, with 500 draws per pair on each of two sets. Each draw takes 200 rows at random from the pair's rows:
- **P:** `calibrate` on their careful labels, which is pgdocket as today.
- **F:** `calibrate` on their free labels, as if careful.
- **PP200 and PP100:** the remedy above, with 200 or 100 careful labels and the free labels of every row. Its candidates and stopping are `calibrate`'s, starting at 58 careful labels at or above the candidate.

A miss is a draw where the pair's rows at or above the threshold are below 90 % precision by the careful labels. Vehicle complaints' questions are rare (1–10 % of rows): no arm certified a threshold there with 200 labels, as #51 found.

## How this relates to other work

- **Design-based supervised learning with noisy human labels** (PA-DSL, Chew & Williams, 2026) corrects estimates for noisy labels with an adjudicated subset drawn with known probabilities. #56 tried the same idea for thresholds, with the free label as a proxy on every row. Under `estimate`'s floors it saved no labels.
- **Robust conformalized selection** (Yu, Wei & Jing, 2026) controls a selected set's error when labels are contaminated, asymptotically and under noise models. pgdocket's thresholds stay exact against the labels they are given. #56 measures how far that is from better labels: 15.7 % misses here.

## Limits

- **Neither label is ground truth.** The careful one is an LLM panel's reading of the text; the free one is what the author entered. The study measures what certifying against one costs against the other.
- **The remedy was `estimate`'s interval,** as fixed in the issue. A bound built for proxies, with the proxy's slope fitted on a pilot set of labels for instance, might do better.
- **Three domains,** and thresholds only where 200 labels can certify one (movie and product reviews).

## Reproduce

```bash
docker compose run --rm --no-deps bench imperfect      # needs DecideSQL's data in data/raw/decidesql (see other deciders); about 5 minutes
```
