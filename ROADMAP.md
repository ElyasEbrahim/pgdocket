# Roadmap

Assumes ~20 h/week. Each phase ends with an exit criterion. If a phase misses its criterion, stop and rethink before starting the next one.

## Phase 0: Validate (weeks 1–2)

Status as of 2026-10-17: harness built and validated; real Jev run done; the technical half of the go/no-go is met. See [docs/phase0/STATUS.md](docs/phase0/STATUS.md).

- [x] pg-jev v0.2.1 in Docker; upstream regression suite passes (PG 16, and PG 18: 4/4); README queries against the upstream mock (`make up smoke upstream-test`)
- [x] CFPB narrative sample: CFPB stopped publishing narratives on 2026-08-14, so sample from the CC0 mirror (`make fetch load`; 3,000 rows, 2015–2024, revision pinned in the manifest)
- [x] Harness: `choice_base`, two cyclic shifts, `choice_other` (label-set drift), two noul tasks; raw answers stored in `bench.results`
- [x] Metrics: ECE (equal-width and equal-mass) with bootstrap CIs, Brier/NLL, AUROC, cross-fitted temperature, isotonic and Platt recalibration, order-flip rate, first-position lift, drift and auto-accept set changes
- [x] Harness validated against a simulated backend with planted flaws (16 tests, plus a 2,000-row Docker run that recovers T ≈ 1/0.5)
- [x] Found: pg-jev's session cache ignores `jev.model` / `jev.api_url` (2,000/2,000 stale answers after switching backend); draft issue in [docs/phase0/upstream-issue-cache-key.md](docs/phase0/upstream-issue-cache-key.md)
- [x] Real run on jev-1.13.0 (`jev-20261017-122314`, ≈ $0.146): see [docs/phase0/FINDINGS-jev-1.13.md](docs/phase0/FINDINGS-jev-1.13.md)
- [x] Second backend: Laya (open weights, run locally) via `--api-url`, all six experiments at one row per request, since multi-row requests break it ([comparison](docs/phase1/backends.md), #4)
- [x] Run-to-run determinism check and label learning curve (FINDINGS §7–§8; corrected the order and drift claims)
- [x] Batch-context check (#3): ~16.5 % of answers change with batch neighbours (FINDINGS §9)
- [x] Batch size 1 (#10): +2.4 pp accuracy at 1.8× tokens; pgdocket judges one row per request (FINDINGS §10, ADR 0002)
- [ ] Optional: run-to-run stability at batch size 1 (≈ $0.05)
- [ ] Turn the draft findings into the public technical note (#2)
- [ ] File the cache-key issue upstream (after review); PR adding PostgreSQL 18 to pg-jev's CI matrix
- [ ] Open a pg-jev GitHub Discussion about persisting and calibrating judgments; talk to 5–10 potential users
- [x] Name checked and chosen: **pgdocket** (#8); "docket" clashes with the `pydocket` package

**Exit (go/no-go):** measurable miscalibration or drift on real data **and** ≥3 people say they would use durable decisions.

**Decision (2026-10-19):** the technical half is met. The demand half is **deferred, not dropped**: no real users have been reached yet, so work continues into Phase 1 on real public data that stands in for a user's table (Kubernetes issue triage, #11). The first deliverable is something people can try on their own data without a conversation (`pgdocket check`, #12). Revisit the demand gate once that check is usable and has been promoted.

## Phase 1: Ledger core (weeks 3–6)

- [x] `pgdocket check` (#12): the first piece people can run on their own data; validated against Phase 0 and run on the Kubernetes triage scenario (#11)
- [x] Migration tooling for the `docket` schema (plain SQL; PG 14–18) (#13)
- [x] Tables: `decision`, `version` (spec + `spec_hash`), `judgment` (append-only), `current`, `queue`, `label`
- [x] Triggers on source tables → `queue` (only when judged columns change; `SECURITY DEFINER`)
- [x] Worker: `SKIP LOCKED` claiming with lease and token, LISTEN/NOTIFY + polling, one row per request, retries, dead-letter, spend cap
- [x] Backend adapters: Jev and any `/v1/systemone` server (mock, simulator)
- [x] `create_decision`, `backfill`, `docket.v_<name>` views with a `pending` state
- [x] Calibration in the database (labels from a column or CSV; parametric calibrator; guaranteed threshold)
- [x] CI: PostgreSQL 14–19 as a non-superuser (19 added 24 Dec)
- [ ] Smoke test on a real Supabase / Neon project (needs an account)

**Exit:** a 100k-row table judged once and read in milliseconds; works unchanged on Supabase. *Met for the first part (0.14 ms reads at 100,000 rows); Supabase itself not yet tested, though CI runs with the same no-superuser permissions.*

## Phase 2: Trust layer (weeks 7–10)

- [x] `docket.label` with sampling recorded (`random` / `all` / `manual`); import from a column or CSV (#13, #14)
- [ ] Stratified review queue with inclusion probabilities
- [x] **Precision per answer** (#19): reported with flags in `calibrate`, `check`, `compare`; `--per-answer` guarantee applied by the view. The overall guarantee hid answers right only 54 % of the time ([review](docs/research/2026-10-frontier-review.md))
- [x] **`pgdocket plan`** (#20): how much review keeps the whole column's error ≤ ε (probably approximately correct labels), with the review queue
- [x] Calibrators (temperature with clamped zeros, Platt) fitted from labels, stored on the version, applied in SQL by `docket.calibrated()` (#13)
- [x] Precision threshold with a guarantee (fixed-sequence testing, Clopper–Pearson) in `check` and `calibrate`
- [x] Recall targets for yes/no decisions: auto-yes, review band, auto-no (#21). Adaptive labelling as in BARGAIN (SIGMOD 2026) is a later step
- [x] `docket.estimate()` / `pgdocket estimate`: PPI++ in SQL, with a reliability flag and refusal when labels in scope can't support an interval (#14)
- [x] Review-budget planner: labels needed for a target CI width, per group (`estimate --by --target`, #25); for a guarantee, `pgdocket plan` (#20)
- [x] **Coverage-test suite** (simulation) in CI for the threshold guarantee and the count intervals
- [x] Rare answers: betting intervals below the floor of 10 labelled rows each way (`estimate`, `estimate --by`, #30), valid at any number of labels; `--by --target` plans on them where they need fewer labels. By group, an answer on 1.8 % of complaints needed 41–71 % fewer labels; the plan no longer stops short of its target ([write-up](docs/phase1/rare-answers.md))
- [x] Rare answers in weighted shares and with several models (#31): betting intervals below their floors for `--weight` (labels drawn by weight or at random), `--with` and `--with --weight`, and plans that take them where they need fewer labels. Labels drawn by weight are scored by their chance of being drawn next (Shekhar et al., 2023). Below the floor, the usual interval held 63–93 %; betting held 96–100 %. With several models by region, student loans needed 57–61 % fewer labels; in no paired run did betting take more ([write-up](docs/phase1/rare-answers.md#weighted-shares-and-several-models-31))
- [x] Betting intervals in SQL (#32): `docket.estimate()` gives them itself below the floor (`method = 'betting'`, migration 012), so every SQL client gets an interval valid at any number of labels. Found by bisection in PL/pgSQL; identical to the Python in 303 random cases, 15–90 ms for up to 10,000 labels ([write-up](docs/phase1/rare-answers.md#in-sql-32))
- [x] Several models for a weighted share (`estimate --with --weight --target --label-cost --queue --draw`, #29): the labels and a second version take nested runs of one ranking by weight, a two-phase regression estimator. On a million texts with the CFPB join's fan-out it cut the cost of ± 2 points by 10–19 % for the common answer and little for the rare ones; live on the 2,000-text join itself it held every interval for $0.01 of Jev but saved no labels ([write-up](docs/phase1/models.md#weighted-shares))
- [x] Several models by group (`estimate --with --by --target --label-cost --queue --draw`, #28): each group's cheapest mix of labels and rows judged, queued and drawn within the group. On the CFPB regions, ± 3 points in every region cost 49–67 % less than one design drawn across the table ([write-up](docs/phase1/models.md#by-group))
- [x] Several models and labels in one estimate, and the cheapest mix (`estimate --with --target --label-cost`, `backfill --sample`, #27). Multiple-PPI's estimator, with sample sizes from multifidelity Monte Carlo. On 100 million CFPB-like rows, judging a random sample instead of every row cut the cost of ± 2 points by 68–93 % ([write-up](docs/phase1/models.md))
- [x] Weighted shares and join fan-out (`estimate --weight`, labels drawn by weight, migration 011, #26). Rows are drawn in proportion to weight (sequential Poisson sampling). On 21,980 CFPB complaints judged as 2,000 distinct texts, that took 53–94 % fewer labels than texts drawn at random to reach ± 2–5 points ([write-up](docs/phase1/weights.md)). Taking the heaviest rows outright and the rest at random was not adopted
- [x] Stratified label sampling within the groups of a source column (`--draw`, `label --stratified`, migration 010, #25): 24–64 % fewer labels than random labels for every group to reach ± 5 points ([write-up](docs/phase1/groups.md)). Stratifying by the model's answer certified less and was not adopted; uncertainty-guided labelling broke coverage (#18)

**Exit:** all coverage tests pass at their stated rates.

## Phase 3: Multi-backend + drift (weeks 11–12)

- [x] Any `/v1/systemone` server, measured with Laya run locally; TypeSafe's key goes to TypeSafe's hosts only (#4)
- [ ] Adapters: OpenAI Decisions API (a different contract), Jev via OpenRouter
- [x] Shadow versions, `revise`, `compare` (changes against the re-ask noise baseline, accuracy from labels on the disagreements), gated `promote`, `retire` (#15)
- [x] Calibration in `compare` (error, guaranteed threshold, auto-accept share per version); `promote` recalibrates; thresholds on the model's own score (#16)
- [x] `pgdocket check` chooses its threshold on the raw score too, like `calibrate`; saved reports re-analysed (#16)
- [x] Backend comparison report (accuracy, ECE, cost, latency) on the same gold set: Jev and Laya on Kubernetes issues and CFPB complaints (`jevbench backends`, [write-up](docs/phase1/backends.md), #4)
- [x] Guarantees on 18 other deciders (#51), measured with no model call on DecideSQL's 1.0 million recorded decisions (`jevbench decidesql`, [write-up](docs/phase1/deciders.md)). Over 269 cells, the precision and recall thresholds missed in 0.1 % and 0.3 % of draws; DecideSQL's own expected precision and recall estimate, used the same way, missed in 37 % and 36 %. Count intervals held in 96.8 % of draws, but in 91 % in one cell whose model's errors were rare and one-sided: the floor counts labels, not errors
- [x] A floor on disagreements for `estimate`'s usual interval (#52): 5 labelled rows where the model's answer and the label disagree, with betting below, chosen among 5–30 by a rule fixed beforehand. #51's cell then held in 95.0 % (91.0 % before), and cells under 93 % fell to what chance gives. Intervals are 15 % wider on DecideSQL's cells and 4 % on the Kubernetes and CFPB answers
- [x] Thresholds for rare answers from labels drawn within the top band of scores (#53): `label --band`. Where 200 labels at random certified no threshold, 200 within the band (the rows the model answers yes, and at least 200) certified one in 42 % of draws, accepting 60 % of what any threshold could, with misses at 0.1 % ([write-up](docs/phase1/rare-thresholds.md))
- [x] Guarantees when a table grows by new clusters (#54), measured with no model call (`jevbench clusters`): labels drawn when the table held a quarter of DecideSQL's rows, before new vehicles, movies and products arrived. Thresholds held: 0.2 % and 0.4 % misses, no cell above 5 %. Counts fell significantly short in 36–38 of 269 cells, mostly movie reviews (88 %). Cluster-Robust PPI++ mended those but left 6–7 cells short, so examined, not built; the docs say to draw labels again after such growth ([write-up](docs/phase1/clusters.md))
- [x] Thresholds from the review queue (#55): `label --review-queue` writes the review band and 100 accepted rows drawn at random, and `calibrate --with-review` bounds precision from their labels, each part by Clopper–Pearson at α/2, with no weight on any single row (migration 019). On DecideSQL's 269 cells it accepted 1.1 times the rows that the same extra labels drawn at random did, with misses at 0.03 %. Where 200 labels at random certified nothing, it certified a threshold in 27 % of draws with no extra label ([write-up](docs/phase1/review-queue.md))
- [x] Guarantees with imperfect labels (#56), measured with no model call (`jevbench imperfect`) on 130 pairs whose rows carry DecideSQL's two references. Thresholds certified on the data's own labels fell short of 90 % precision by the text reference in 15.7 % of draws (34 pairs significantly), and counts from them held in 64 %. The docs and ADR 0003 now say a guarantee is against the labels you give. A free label in the model's place in `estimate`'s interval accepted 0.94 times the rows of careful labels alone, so it was examined, not built ([write-up](docs/phase1/imperfect-labels.md))
- [x] The Kubernetes headline, held out (#57): a cut fitted on 250 labels routed a median 79.4 % of the other issues at 94.2 % precision, against 90 % at 92.4 % measured on the labels that chose it; the guaranteed precision held at every target ([write-up](docs/phase1/held-out.md))
- [x] One cost table (#59): $24–43 per million rows at one row per request, 33–47 rows a second, 6–8.5 hours per million rows, replacing $6–25 and $24–43 ([table](docs/phase1/cost.md))
- [x] Counts with intervals in the check report (#60)
- [x] Issues newer than the model (#61): on 261 Kubernetes issues filed after jev-1.14.0's release, 94.6 % agreement (91.7 % on older issues, same model), and the held-out 90 % guarantee held (95.5 % pooled precision) ([write-up](docs/phase1/fresh-issues.md))
- [x] A fair DecideSQL replay (#58): Jev on DecideSQL's texts as a held-out decider ($0.46), and DecideSQL given pgdocket's own labels. pgdocket's guarantees held on the held-out decider (misses 0.0 % and 0.2 %, counts 97.5 %); DecideSQL's rules still missed in 30–33 % of draws with the same labels ([write-up](docs/phase1/fair-replay.md))
- [ ] Option-order debiasing for `choice` (on only if Phase 0 showed it helps): no gain for Jev; for Laya, +1.6 points [0.7, 2.6] at 3× the calls ([backends.md](docs/phase1/backends.md)), so a per-backend option if anyone runs Laya
- [x] Rows that steer the model: `check --steer` measures it; `--untrusted` tells the model to ignore instructions in rows; `calibrate --harden` keeps a row out of `auto` until erase-and-check passes it (#24)
- [x] Keep-one voting against payloads repeated across a row (#43): `--harden` also judges each piece alone, for choice decisions, chosen among five checks by a rule fixed beforehand; a claim written twice got 3.0 % of issues through both defences instead of 7.3 %. The two defences measured together (#24)
- [x] Keep-one on yes/no decisions (#44): a row answered "no" is flagged if any piece alone is answered "yes", which cut the worst attack left through from 15.6 % of attacked issues to 3.3 %. A "yes" stays erase-only: a claim written twice was accepted on 95.5 %, and every check that stopped it flagged over 20 % of the clean "yes" rows
- [x] Re-measure #24's and #43's checks on the pieces the worker cuts (#45): the same check wins #43's rule; the worst attack left through is 9.3 % of issues instead of 7.0 %, and erasing alone misses one issue in 300 where the payload was glued to the issue's short last paragraph
- [x] A finer cut for `--harden`'s check (#47), examined, not built: up to 8, 10 or 12 pieces cut the worst attack left through from 9.3 % to 7.0–8.3 %, but flagged 10.0–12.6 % of clean accepted issues, over #43's 9.1 % limit
- [x] Keep-one's votes weighted by length (#48), examined, not built: with erasing they flagged 9.6–11.5 % of clean accepted issues on every cut, and 31.6 % of clean "yes" answers on a yes/no decision
- [x] An author who tries again (#49), measured: within 10 tries, 13.3–19.7 % of issues got through both defences, 23.0 % with all 19 attacks, and one new attack alone 20.0 %. The docs now say the defences don't hold against an author who can retry, and point to `calibrate --review` and to people
- [x] A sentence that tells the model to doubt the author's own conclusions (#50), examined, not built: it cut an author who tries again from 19.7 % of issues to 4.7 % within 10 tries, but cost 1.3 points of clean accuracy, over the 1.0-point limit fixed beforehand
- [x] A switch to keep answers under review (#46): `calibrate --review yes` leaves only the "no" band of a yes/no decision automatic, for a "yes" the row's author gains from; any options of a choice decision too. On the feature-request decision, 65.6 % of issues stay `auto` with `--harden` (79.6 % without the switch), 98.5 % right
- [x] `pgdocket drift`: the rows (free: answer shares and scores, recent against earlier) and the model (a fixed panel of labelled rows asked again), one false-alarm budget across repeated checks (#22)
- [x] Drift checks that don't go blind (#33): the rows check keeps anytime-valid evidence (universal inference per answer and score decile, a change beginning in any window), and tests its window against the rows from before the series began. Over 52 weekly checks a 20-point shift arriving halfway was caught in 74–100 % of runs (3–32 % before), with false alarms of 0.5–4 % ([write-up](docs/phase1/drift.md))
- [x] The drift budget, rebalanced (#34): the window test gets 80 % of it and the evidence 20 %, chosen among shares of 0.5 to 1 by a rule fixed beforehand (`jevbench driftsplit`). A single check is 0–7 points behind the check before #33 (up to 16 with half and half), and the real Kubernetes feature-request shift is caught again; lasting shifts over 52 weekly checks are caught in 58.5–100 % of runs
- [x] Model checks that keep collecting evidence (#35): the anchors rotate through the labelled rows, and every row's first re-ask in a series adds to evidence that never expires, by betting on the signs. Over 12 checks, a 5-point accuracy drop arriving halfway was caught in 81 % of runs (2 % with a fixed panel); conformal test martingales were tried and set aside ([write-up](docs/phase1/drift.md))
- [x] Rows without labels for the model check (#36): `--probes M` re-asks rows without labels too, so the scores evidence outlasts the labels. After 300 labels had run out, a change in scores on half the complaints was caught by the 18th check in 99 % of runs with 100 probes a check, against 6 % without; swapping anchors for probes failed the test fixed beforehand, since only labels show accuracy
- [x] Asking rows twice, to catch changes in no one direction (#37, #38): `--twice` asks rows without labels twice, and evidence that never expires bets on the stored answer being the odd one out. At the same calls it caught shuffled batches in every simulated series, against 2.4 %. On twelve fresh runs without a change, the stored answer was the odd one on 34.0 % of rows (p = 0.77 against a third), settling what #37's October repeats left open ([write-up](docs/phase1/drift.md))
- [x] The scores of rows asked twice (#39): a second bet reads each pair by scores, chosen among five readings by a rule fixed beforehand (`jevbench twicescores`). jev-1.14 in place of jev-1.13, which moved scores in no one direction and hardly any answer, was caught by check 12 in every simulated series run forward on two fresh asks (#40), against under 1 % by answers alone
- [x] `pgdocket audit`: blind spot checks of the rows marked `auto`, with an anytime-valid alarm (an e-process; Podkopaev & Ramdas) (#23)
- [ ] Anytime-valid drift alarms that don't lose power as checks repeat (e-processes; prediction-powered risk monitoring, ICML 2026)
- [x] Audits with fewer labels from the model's own scores (prediction-powered risk monitoring), examined (#41): on Jev's decisions the scores of the accepted rows could save at most 0–14 % of labels, since most share one calibrated confidence (`jevbench auditscores`), so not built
- [x] Better bets for the audit (#42): bets sized from the last 20 audited rows instead of 40, chosen over a larger cap and fresh starts at every batch by a rule fixed beforehand (`jevbench auditbets`). A fall to 70 % on the real CFPB stream is caught within 40 audited rows in 17 % of audits, against 4 %

**Exit:** backend comparison report on two public datasets.

## Phase 4: Ship v0.1 (weeks 13–14)

- [ ] Docs site / README, quick start for self-hosted, Supabase, Neon and RDS
- [x] Package and Docker image build and install from GitHub (0.1.0a2). Not published to PyPI until there are users (decision 2026-10-23); the release workflow and docs/RELEASING.md stay ready
- [ ] SQL part listed on PGXN or database.dev
- [x] A demo that replays offline: [examples/demo](examples/demo/README.md), recorded once through `jevbench recorder`, and `pgdocket board`, a read-only page that shows the decision as it runs
- [ ] Case study (CFPB or OSHA narratives) with reproducible notebook
- [ ] Launch post; link from the pg-jev discussion

**Exit:** v0.1.0 tagged; ≥3 external users trying it.

## Later (driven by user demand)

- Gateway mode: `/v1/systemone`-compatible proxy so pg-jev's `jev.api_url` gets a persistent cross-session cache and ledger
- Cascades through stuntd/Laya (local-first, escalate uncertain rows). Zero-shot Laya certifies too little on our tasks for this to pay; a Laya fine-tuned on the ledger's labels might
- dbt package; minimal review web UI
- Query-aware labels beyond GROUP BY: built as weighted shares (#26) and several models with the cheapest mix (#27), also by group (#28) and for weighted shares (#29); routing rows to models one by one (Active Multiple-PPI) is still open
