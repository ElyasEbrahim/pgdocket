**English** | [简体中文](README.zh-CN.md)

# pgdocket

[![CI](https://github.com/ElyasEbrahim/pgdocket/actions/workflows/ci.yml/badge.svg)](https://github.com/ElyasEbrahim/pgdocket/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

**Durable, versioned, calibrated AI decisions for Postgres.** Declare a semantic decision once (*"is this complaint about debt collection?"*). pgdocket keeps the answer stored as data, versioned, calibrated against your own labels, and honest about its uncertainty, in any Postgres and with any decision model.

> **Status: Phase 1 in progress.** Working: [`pgdocket check`](pgdocket/README.md) measures how trustworthy an AI decision is on *your* table; the [ledger](docs/phase1/ledger.md) stores decisions in Postgres and keeps them current as rows change; [`pgdocket estimate`](docs/phase1/counts.md) gives counts with confidence intervals; [`pgdocket compare`](docs/phase1/versions.md) tests a revised decision against the current one before switching. It works with any `/v1/systemone` server, and [Laya, run on your own machine](docs/phase1/backends.md), has been measured against Jev. Not built yet: adapters for other APIs, such as OpenAI Decisions, and a published release. **No one outside the project uses pgdocket yet:** the user phase hasn't started. The repository also contains the design ([REPORT.md](REPORT.md), [ADRs](docs/adr/)) and the Phase 0 benchmark ([findings](docs/phase0/FINDINGS-jev-1.13.md)). Progress is tracked in [issues](https://github.com/ElyasEbrahim/pgdocket/issues) and [milestones](https://github.com/ElyasEbrahim/pgdocket/milestones).

## The problem

[pg-jev](https://github.com/realZachi/pg-jev) lets you filter rows in plain language, such as `WHERE jev(tickets, 'the customer threatens to cancel')`, using TypeSafe's Jev decision model. That's good for exploring. To rely on the answers in production, they need to be stable, comparable and trustworthy, and today they aren't:

- they disappear when the database session ends, so every session judges the whole table again;
- they change when someone adds a label option, or switches model or backend;
- they change when you simply ask again, or send the row alongside different rows (pg-jev's default sends 20 per request);
- a score of `0.7` doesn't mean 70 %, and `count(*)` over AI labels has no error bar;
- they don't run on managed hosts like Supabase, Neon or RDS.

Model calls cost **$24–43 per million rows** at one row per request, measured on complaints and on GitHub issues, and a million rows take 6–8.5 hours to judge ([one table](docs/phase1/cost.md)). So the bottleneck is no longer cost. It's whether people can trust and audit the answers.

## What Phase 0 measured

2,000 real consumer-complaint narratives, judged by jev-1.13.0 through pg-jev, for about $0.30 in API calls in total.

| Finding | Result |
| --- | --- |
| Scores are over-confident | 9-way choice ECE **0.089**; yes/no ECE **0.24–0.38** |
| ~100 labels fix most of it | Calibration on 100 labels removes **45–85 %** of the error, scored on 1,000 rows it wasn't fitted on |
| Asking again changes answers | **4.8 %** of rows change top answer across 3 identical runs |
| Neighbours change answers | Re-batching the same rows changes **~16.5 %** of answers (≈ 5× noise) |
| One row per request is better | pg-jev's `jev.batch_size = 1`: **+2.4 pp** accuracy, +0.05 macro-F1, at 1.8× tokens; raw scores more over-confident (ECE 0.126 against 0.089), the same once calibrated (0.032 against 0.029) |
| Adding an option moves answers | **2.5 %** of answers move to a new catch-all option |
| Scores are coarse | Probabilities come on a 0.01 grid with exact zeros |

Write-up for a general audience: [*Same row, different answer*](docs/notes/2026-10-same-row-different-answer.md). Details, methods and limits: [docs/phase0/FINDINGS-jev-1.13.md](docs/phase0/FINDINGS-jev-1.13.md).

## Install

```bash
pip install "git+https://github.com/ElyasEbrahim/pgdocket"      # Python 3.10+; installed from GitHub
pgdocket --version
```

Or as a container: `docker build -t pgdocket .` from this repository. **New here?** The [5-minute quickstart](examples/quickstart/README.md) runs Postgres, the worker and 60 synthetic support tickets with Docker, through to calibration and trying a change before switching it on. It costs well under $0.01 in API calls. **On real data, offline:** [examples/demo](examples/demo/README.md) takes a decision on Kubernetes issues from check to shadow version, replaying recorded answers with no API key, and the board shows it as it runs.

## Try it on your own data: `pgdocket check`

Point it at a table, the text to send, a question and some labels (an existing column, or a CSV you label by hand). It reports agreement, calibration, a threshold with a stated precision guarantee, consistency and cost. It's read-only, and no row text goes in the report.

```bash
pgdocket check --table public.tickets --key id --text subject,body \
  --kind choice --question "Which team should handle this ticket?" \
  --options billing,technical,security,sales --label-column team --yes
```

On two years of Kubernetes issues, routing to 10 teams (SIGs) with jev-1.13 agreed with the human labels **88.8 %** of the time. With precision ≥ 90 % guaranteed at 95 % confidence, **a cut fitted on 250 labels auto-routed a median 79 % of the other 250 issues, at 94 % precision**. On all 500 labels the cut covers 90 %, but that figure was measured on the labels that chose it ([held out](docs/phase1/held-out.md), [write-up](docs/phase1/kubernetes-triage.md), [report](results/check-k8s-sig/report.md)). The demo's own check of the same question, with jev-1.14, gives 77.6 % at 94.3 % held out ([walkthrough](examples/demo/README.md)). The report also gives each SIG's count of issues with its confidence interval. On 261 issues filed after jev-1.14 was released, which it can't have seen, it agreed with the labels 94.6 % of the time (91.7 % on older issues), and the held-out guarantee held ([details](docs/phase1/fresh-issues.md)). Full usage: [pgdocket/README.md](pgdocket/README.md).

## What pgdocket does, and will do

1. **Stored decisions.** *Built.* Answers live in an append-only ledger and a view you can join and index. New and changed rows are judged automatically, one row per request. 100,000 rows: one row reads in 0.14 ms; on a live stream, the median time from insert to answer was 0.7 s ([details](docs/phase1/ledger.md)). `pgdocket board` shows a decision as it runs, on a read-only page: what is answered automatically and under which guarantee, counts with their intervals, the latest answers, versions and checks ([details](pgdocket/README.md#the-board)).
2. **Calibration on your labels.** *Built.* About 100–200 human labels per decision turn raw scores into probabilities that mean what they say. The view shows the calibrated confidence and an `auto` flag.
3. **Honest numbers.** *Built.* Thresholds come with stated guarantees ("precision ≥ 90 % at 95 % confidence"). Answers that fall short of the target are flagged one by one, and `--per-answer` gives each answer its own guarantee. For yes/no decisions, a recall target also lets rows be answered *no* automatically while keeping, say, 90 % of the real yeses ([details](docs/phase1/recall.md)). Labels drawn at random rarely give a rare *yes* a threshold. Labels drawn within the top band of the model's scores give it one, with the same guarantee ([details](docs/phase1/rare-thresholds.md)). So can the labels people give the review band anyway, with an audit of 100 accepted rows: `calibrate --with-review` ([details](docs/phase1/review-queue.md)). `pgdocket plan` says how many rows people must review for the whole column to be at most, say, 5 % wrong ([details](docs/phase1/review-planning.md)). Counts come with confidence intervals: `pgdocket estimate` combines the model's answers with a random sample of labels (prediction-powered inference). On real Kubernetes issues its intervals held 98–100 % of the time and were 30–50 % narrower than labels alone ([details](docs/phase1/counts.md)). A model as accurate as Jev is there needs more labels for that: at 50–100 labels its common answers often fall back on the betting interval described next, up to 1.9 times wider. For a rare answer, below 10 labelled rows with or without it, the usual interval can't be trusted; a betting interval takes over, valid at any number of labels, in SQL as in the CLI. That floor counts labels, not the model's errors, so since #52 the usual interval also needs 5 labelled rows where the model's answer and the label disagree. With too few of those it had held in only 91 % of draws in one of 269 cells of [other deciders' decisions](docs/phase1/deciders.md#where-estimate-fell-short-the-models-errors-were-rare-and-ran-one-way); with the second floor, 95 %. By group, betting cut the labels an answer on 1.8 % of complaints needed by 40–72 % ([details](docs/phase1/rare-answers.md)). Weighted shares and several models get the same below their floors. With labels drawn by weight, the usual interval had held as little as 63 % of the time there, and betting held 96–100 % ([details](docs/phase1/rare-answers.md#weighted-shares-and-several-models-31)). `--by region` gives a share per group, each corrected with its own labels, and `--target` says how many more labels each group needs. On 2,000 CFPB complaints, labels drawn within groups brought every region to ± 5 points with 36–66 % fewer than labels drawn across the table ([details](docs/phase1/groups.md)). `--weight` handles queries that count a row many times, by what they sum or how often a join uses the row. There the rows that matter are the heaviest, so labels are drawn in proportion to weight. The 2,000 complaints, judged once as distinct texts, stand for 21,980 complaints. Drawing by weight brought their shares to ± 2 points with 112–192 labels, 53–94 % fewer than texts drawn at random ([details](docs/phase1/weights.md)). `--with` combines several models' answers with the labels (Multiple-PPI), and `--label-cost` finds the cheapest mix of labels and rows each model judges. For a share of 100 million rows, judging a random sample instead of every row cut the cost of ± 2 points by 68–93 % ([details](docs/phase1/models.md)). With `--by`, each group gets its own cheapest mix. Bringing every region to ± 3 points cost 49–67 % less this way than with one design drawn across the table ([details](docs/phase1/models.md#by-group)). With `--weight`, the second model judges a longer run of the labels' ranking by weight. On a million texts with the CFPB join's fan-out, that cut the cost of ± 2 points by 10–19 % for the common answer, and saved little for rare ones. Run live on the 2,000-text join itself, every interval held and Jev cost $0.01, but it saved no labels: the heaviest texts get labelled anyway ([details](docs/phase1/models.md#weighted-shares)).
4. **Versions.** *Built.* Changing the question, options or model creates a shadow version. `pgdocket compare` judges a sample under both versions and reports which answers changed beyond run-to-run noise. It also reports which version is more accurate. Only the rows where the versions disagree need labels for that. On Kubernetes routing, dropping the option descriptions saved 14 % of tokens and moved 3.3 % of answers beyond noise. Labelling the 13 disagreements showed the descriptions were worth keeping (v1 right 8 times, v2 twice). With all labels, they also let 95 % of issues be auto-routed at the guaranteed 90 % precision, instead of 90 %. `promote` recalibrates the new version, so automation carries over ([details](docs/phase1/versions.md)).
5. **Drift checks.** *Built.* `pgdocket drift` checks the two assumptions behind every guarantee. The first is that recent rows still look like the earlier ones; this check is free, from the answers already stored. The second is that the model still answers labelled rows as it did; this check asks some of them again, rows it hasn't asked yet in the series. Alarms share one false-alarm budget across repeated runs, and both checks also keep evidence that never expires, so a change that lasts still shows after months of checks. Over 52 weekly checks, a 20-point shift arriving halfway was caught in 67.5–100 % of runs, against 3–32 % before. On stored Jev answers, false alarms stayed at 0.5–4.5 % over a series of checks, and real shifts of 13–17 % in CFPB and Kubernetes labels were caught. Removing the option descriptions was caught from the model's scores. Over 12 model checks, a 5-point accuracy drop arriving halfway was caught by the end in 81 % of runs, against 2 % before. Rows without labels, re-asked as well, keep the evidence on the model's scores growing once every labelled row has been asked. Asked twice, they also show answers and scores that changed in no one direction, which no other check sees. Shuffled batches were caught in every simulated series, against 2.4 % before. jev-1.14 in place of jev-1.13, run forward on two fresh asks, was caught in every simulated series, against under 1 % from the answers alone. On fresh runs without a change, the test held ([details](docs/phase1/drift.md)). `pgdocket audit` checks the accepted answers themselves. People label a few auto-accepted rows per batch without seeing the AI's answer, and an anytime-valid test alarms once precision is demonstrably below target; it can be read after every batch without raising the false-alarm rate. On real streams it raised no false alarm, and a fall to 70 % was caught in 93 % of audits ([details](docs/phase1/audit.md)).
6. **Rows that try to steer the model.** *Built.* When outsiders write the rows, they can write text aimed at the model. On 300 Kubernetes issues, a counterfeit routing policy appended by the issue's author sent 98.7 % of them to the team the author chose, and `auto` accepted 93.3 %: steered answers come out fully confident.
   - `pgdocket check --steer` measures this on your own table.
   - `--untrusted` tells the model to ignore instructions in the rows; that policy then steered 1.3 % of issues.
   - `calibrate --harden` lets a row be `auto` only once it passes a check. No answer may change when any one paragraph is removed (erase-and-check). The paragraphs are also judged alone (keep-one): for choice decisions they must not favour another answer, and for a yes/no row answered "no", none of them may be answered "yes". Erasing caught nearly every steered row `auto` would have accepted, including misleading claims the sentence can't stop; it missed one issue in 300.
   - Together, every attack in our first set got through on at most 0.3 % of issues, except misleading claims written more than once. Keep-one cut a claim written twice from 7.3 % to 3.7 %. Attacks written later against the check did worse: the claim in three wordings, two of them inside the issue's own paragraphs, got 20.0 % through. Together the defences sent 8.5 % of clean accepted rows to review, and kept 82 % of issues `auto` instead of 95 %. These numbers are on the paragraphs the worker cuts, which often glue a payload to the issue's own text.
   - **They don't hold against an author who can try again.** Allowed 10 versions of the same issue, an author who saw the model's answer got 19.7 % of issues through both defences. One who saw only whether the issue went where they wanted got 13.3 %. With all 19 attacks we wrote, 23.0 % got through. Where the people who write the rows gain from the answer, keep that answer under review or leave the decision to people ([details](docs/phase1/steering.md#an-author-who-tries-again)).
   - On a yes/no decision, measured on the worker's own pieces, keep-one cut the worst attack towards a "no" from 15.6 % of the attacked issues to 3.3 %. A "yes" is harder: a claim written twice was accepted on 95.5 %, and nothing stopped it without sending over 20 % of the clean "yes" rows to review. Where the row's author gains from a "yes", `calibrate --review yes` keeps every "yes" under review and the "no" band automatic: 66 % of issues stayed `auto` there, 98.5 % of them right ([details](docs/phase1/steering.md)).
7. **Runs anywhere.** *Built and tested on PostgreSQL 14–18 as a non-superuser.* Plain SQL plus an external worker, no untrusted extension. Not yet tested on Supabase, Neon or RDS themselves.
8. **Any backend.** *Built.* pgdocket speaks the `/v1/systemone` API, so it can use TypeSafe's Jev or a model you run yourself; TypeSafe's key goes only to TypeSafe. On the same labelled rows, Laya (open weights, run locally, no API cost) was right 38 % of the time on Kubernetes routing, where Jev was right 88.8 %. The guarantees held: pgdocket would have sent all of Laya's answers to review rather than promise a precision it doesn't have. Calibrated on 2,000 CFPB labels, Laya's probabilities were as reliable as Jev's. An issue's author steered Laya far less than Jev, mostly because Laya reads only the start of a long issue; written first, a counterfeit policy still steered 21 %, and `--untrusted` never reached the model ([details](docs/phase1/backends.md)).
   - **18 other deciders, with no model call.** DecideSQL ships 1.0 million recorded decisions from 3 decision models, 12 LLMs and 3 small models, on vehicle complaints, movie reviews and product reviews. pgdocket was replayed on them with 200 labels per question, in 269 cells:
     - The precision and recall thresholds missed in 0.1 % and 0.3 % of draws, and in no cell above 5 %.
     - DecideSQL's own expected precision and recall estimate, used the same way, missed in 37 % and 36 % of draws. Its count intervals held in 23 %.
     - pgdocket's count intervals held in 96.8 % of draws, but fell to 91 % in one cell. A second floor added in #52 lifts that cell to 95 % (see 3 above).
     - **Held out (#58):** Jev, which isn't among the 18, answered DecideSQL's questions on its texts ($0.46). These answers are new: no choice in pgdocket was made on them, though earlier choices used Jev's answers on other data. On its 21 cells, pgdocket's thresholds missed in 0.0 % and 0.2 % of draws (worst cell 1.8 %), and its count intervals held in 97.5 %. Given pgdocket's own random labels, DecideSQL's rules still missed in 30–33 % of draws. Where both accept rows (common questions), pgdocket took 81–85 % of what any threshold could, and DecideSQL 97–100 %, missing in 26–43 % ([details](docs/phase1/fair-replay.md)).
     - The cost: with 200 random labels, pgdocket certified no threshold for questions answered yes on 13 % of rows or fewer, and it dismissed far fewer rows than a perfect threshold could ([details](docs/phase1/deciders.md)).
     - For those rare questions, `label --band` now draws the labels within the top band of the model's scores (#53). 200 of them certified a threshold in 42 % of draws, accepting 60 % of what any threshold could, with misses at 0.1 % ([details](docs/phase1/rare-thresholds.md)).
     - When the table grew fourfold by new vehicles, movies or products after the labels were drawn (#54), the thresholds still held: 0.2 % and 0.4 % misses, no cell above 5 %. Counts fell significantly short in 36–38 cells, mostly movie reviews (88 % instead of 95 %). After such growth, draw labels again ([details](docs/phase1/clusters.md)).
     - Review labels (#55): from the band people review anyway and 100 audit labels, `calibrate --with-review` accepted 1.1 times the rows that the same extra labels drawn at random did, with misses at 0.03 %. Where 200 labels at random certified nothing, it certified a threshold in 27 % of draws, with no extra label ([details](docs/phase1/review-queue.md)).
     - Imperfect labels (#56): thresholds certified on the data's own labels (critics' verdicts, star ratings) fell short of 90 % precision by what the text says in 16 % of draws, and 84 % on movie reviews. A guarantee is against the labels you give, so label what the decision means. Using such a free column in the model's place saved no careful labels ([details](docs/phase1/imperfect-labels.md)).

Architecture and SQL sketch: [REPORT.md §4](REPORT.md#4-the-recommended-project-docket). Decisions so far: [docs/adr/](docs/adr/).

## Quick start: the Phase 0 harness

Requires Docker. Everything runs in containers.

```bash
make up            # Postgres 16 + pg-jev v0.2.1, pg-jev's mock API, a simulated backend
make test          # harness unit tests
make smoke         # pg-jev's README queries against the mock
make fetch load    # 2,000 CFPB complaint narratives (CC0 mirror) → Postgres
make bench         # all experiments on the simulated backend → results/<run_id>/report.md
```

To run against the real Jev API, copy `.env.example` to `.env`, add your TypeSafe key, then:

```bash
make bench BACKEND=jev ARGS=--yes   # prints the estimated spend; refuses anything over $1
```

More commands (determinism, learning curve, batch context): [harness/README.md](harness/README.md).

## Repository map

| Path | What |
| --- | --- |
| [REPORT.md](REPORT.md) | Project report: pg-jev teardown, research survey, candidates, design, evaluation plan, risks |
| [ROADMAP.md](ROADMAP.md) | Phased plan with exit criteria |
| [CHANGELOG.md](CHANGELOG.md) | What changed, by date |
| [docs/adr/](docs/adr/) | Architecture decision records |
| [docs/phase0/](docs/phase0/) | Phase 0 findings, status, draft upstream issue |
| [docs/notes/](docs/notes/) | Public write-ups |
| [docs/phase1/](docs/phase1/) | Phase 1 results: the ledger, counts with error bars, version comparison, Kubernetes triage |
| [pgdocket/](pgdocket/) | The product: `pgdocket check`, the ledger and worker, `estimate`, `compare` |
| [examples/](examples/) | The [5-minute quickstart](examples/quickstart/README.md), and option files for the example checks |
| `pyproject.toml`, `Dockerfile` | Packaging: the `pgdocket` command and the worker image ([releasing](docs/RELEASING.md)) |
| [harness/](harness/) | Benchmark harness: `jevbench` CLI, simulated backend, tests |
| [results/](results/) | Benchmark reports from the runs cited in the findings |
| `docker-compose.yml`, `Makefile` | The benchmark stack and its commands |

## Sources

Every source, grouped by the feature it shaped and with what each was used for, is in [REFERENCES.md](REFERENCES.md).

## Contributing

This is a single-maintainer project. Issues and questions are welcome; pull requests are not accepted for now. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache-2.0](LICENSE). Copyright 2026 ElyasEbrahim.
