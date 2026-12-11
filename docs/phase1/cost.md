# Cost and speed: one table

*2026-12-11 · issue #59 · from runs already stored; no new model calls*

The docs gave two cost ranges: **$6–25 per million rows** in the README and **$24–43** in the October frontier review. They came from different rows:
- **$6–7** came from pg-jev's short example rows, at jev-1.13's list price. It was never measured on this project's data.
- **$24–43** came from measured runs, one row per request: CFPB complaints, then Kubernetes issues.

This page replaces both with one table of what was measured. Every figure is at jev-1.13's list price, $0.042 per million input tokens (output tokens are free). Speeds are with TypeSafe's hosted API from this machine.

## The table

| data · question | rows per request | tokens per row | cost per million rows | rows per second, measured | backfill: 100,000 rows · 1 million rows |
| --- | ---: | ---: | ---: | ---: | --- |
| CFPB complaints · which product (9 options) | 20 | 314 | **$13** | 571 (pg-jev, 2,000 rows in 3.5 s) | 3 min · 29 min |
| CFPB complaints · which product (9 options) | 1 | 564–569 | **$24** | 33 (pg-jev, 2,000 rows in 60.9 s); 47 (`check`, 500 in 10.7 s) | 35–51 min · 6–8.4 h |
| Kubernetes issues · feature request? (yes/no) | 1 | 839 | **$35** | 35 (`check`, 605 requests in 17.3 s) | 48 min · 8 h |
| Kubernetes issues · which SIG (10 options, described) | 1 | 1,019 | **$43** | 35 (`check`, 605 requests in 17.5 s) | 48 min · 8 h |
| Kubernetes issues · which SIG, options not described | 1 | 884 | $37 | – | – |

**pgdocket judges one row per request by default.** Batching 20 rows changed 15 % of routing answers and cost 8 points of accuracy on Kubernetes issues, and 2.4 points on CFPB complaints ([findings §10](../phase0/FINDINGS-jev-1.13.md), [Kubernetes triage](kubernetes-triage.md)). So the range that applies is **$24–43 per million rows at 33–47 rows a second**. A million rows takes 6–8.5 hours to backfill, and a 100,000-row table under an hour.

**What sets the cost:** the length of each row's text, plus the question and the options sent with every row. The Kubernetes issues were cut to 2,000 characters of body. Their option descriptions added 14 % of tokens ([versions](versions.md)).

**What sets the speed:** requests in flight, not the model.
- `check` and the worker send 16 requests at a time; pg-jev sends 32. Both gave 33–47 rows a second.
- Jev answering DecideSQL's texts (#58), at 16 in flight, ran 45 requests a second over 25,216 requests, each a text with 1–9 questions.
- Live, the worker's median time from `INSERT` to stored answer was 0.71 s, and 3.0 s at the 95th percentile ([ledger](ledger.md#live-kubernetes-issues-arriving-one-by-one-real-jev)).

## Corrections this makes

- **README:** "$6–25 per million rows" becomes this table's $24–43 for one row per request ($13 at 20 per request).
- **[Ledger](ledger.md):** "expect roughly 100–150 rows/s" with Jev was a projection from the simulator, never measured. Measured runs give 33–47 rows a second, so 100,000 Kubernetes-length rows take about 50 minutes, not 11–17. The cost there, about $4, stands.
- **[ADR 0003](../adr/0003-human-labels-are-the-oracle.md)** and the [frontier review](../research/2026-10-frontier-review.md) now point here.

## Limits

- **Throughput above 32 requests in flight** wasn't measured, and the API's rate limits weren't tested. A dedicated backfill of 5,000 Kubernetes issues through the worker would measure it, for about $0.21.
- **One price.** jev-1.13's list price is applied throughout, including to later models; check the current price before quoting a figure.
- **Labels cost more than judgments.** At $1 a label, one label costs as much as 42,000 judgments ([models](models.md)). For most tables, the labels are the cost that matters.
