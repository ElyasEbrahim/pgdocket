# Issues newer than the model

*2026-12-14 · issue #61 · data: 261 kubernetes/kubernetes issues filed after jev-1.14.0's release · evidence: [results/check-k8s-fresh](../../results/check-k8s-fresh/report.md), [held out](../../results/fresh/heldout/report.md) · $0.012 of Jev calls, recorded for replay*

Every guarantee before this was measured on public data the model may have seen in training: CFPB complaints, Kubernetes issues up to June 2026, and DecideSQL's texts. If it had, its answers there could be better than on a team's new rows.

TypeSafe released jev-1.14.0 on 14 October 2026. So this check uses every Kubernetes issue that:
- was filed from 15 October to 13 December 2026;
- carries exactly one of the 10 SIG labels in scope.

That is 261 issues. It ran `pgdocket check` as in #11, one row per request, through `jevbench recorder`, which keeps the answers for exact replay. The rule was fixed in #61 before any call.

## Results

| | issues newer than jev-1.14 (Oct–Dec 2026) | older issues, same model (Jan–Jun 2026) | older issues, jev-1.13 (#11) |
| --- | ---: | ---: | ---: |
| issues | 261 | 300 | 500 |
| agreement with the SIG labels | **94.6 %** [92.0, 96.9] | 91.7 % | 88.8 % [86.0, 91.4] |
| calibration error, raw | 0.022 | – | 0.073 |

**Held out, as in #57,** with the cut fitted on half the fresh issues and measured on the other half, 1,000 splits:
- At a 90 % target, a cut was certified in every split. It auto-routed a median **98.5 %** of the other half, at **94.7 %** median precision (95.5 % pooled).
- **The precision claim holds on data newer than the model** (rule 1).
- At 95 %, a cut was certified in only 6.7 % of splits, so that target was not tested.

**No sign that public data flattered the model.** On issues it can't have seen, jev-1.14 agreed with the maintainers' labels more often (94.6 %) than on the older issues it might have seen (91.7 %). Earlier results on public Kubernetes issues don't look inflated by training exposure.

## Limits

- **Two months, 261 issues,** and only issues that already had their SIG label by 14 December. Issues still waiting for triage may be harder.
- **One project and one model.** Kubernetes issues are written by engineers for engineers, much like the text the model learned from. A customer's ticket queue could differ in other ways.
- **"Newer than the model" means after its release.** The training cutoff may be earlier still, which only makes these issues fresher.

## Reproduce

```bash
PYTHONPATH=harness python3 -m jevbench.ghissues --start 2026-10 --end 2026-12 --out data/raw/github_kubernetes_fresh.jsonl
docker compose run --rm bench load-github --input data/raw/github_kubernetes_fresh.jsonl --table demo.k8s_fresh_all
docker compose exec -T db psql -U postgres -d bench -c "CREATE TABLE demo.k8s_fresh AS
  SELECT number, created_at, title, body, sig FROM demo.k8s_fresh_all
  WHERE created_at >= '2026-10-15' AND created_at < '2026-12-14'
    AND sig IN ('node','api-machinery','scheduling','network','storage','apps','auth','cli','testing','instrumentation')"
# 261 issues: filed 15 Oct–13 Dec, with exactly one sig/ label, in scope. Then, replaying the recorded answers:
RECORDER_STORE=results/fresh/recording.jsonl docker compose --profile demo up -d recorder
docker compose run --rm --entrypoint python bench -m pgdocket check --table demo.k8s_fresh --key number \
  --text title,body --kind choice --question "Which Kubernetes SIG (special interest group) should handle this issue?" \
  --options-file examples/k8s_sig_options.json --label-column sig --sample 500 \
  --backend http://recorder:8090/v1/systemone --model jev-1.14.0 --yes --out results/check-k8s-fresh
```
