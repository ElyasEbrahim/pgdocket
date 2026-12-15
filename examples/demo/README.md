# A walkthrough on real Kubernetes issues

`walkthrough.sh` takes one decision ("which Kubernetes SIG should handle this issue?") through pgdocket:
1. check it;
2. run it live;
3. label it;
4. get a guarantee and counts;
5. keep checking it, with a drift check and an audit (both free);
6. try a change as a shadow version;
7. watch the checks catch a shift in the issues.

It runs on 3,884 kubernetes/kubernetes issues with the SIG labels the maintainers applied, in its own database (`pgdocket_demo`), recreated on every run. Step B2 adds the 261 issues filed after the model's release ([#61](../../docs/phase1/fresh-issues.md)).

**Every answer comes through `jevbench recorder`,** so the walkthrough runs two ways:

```bash
MODE=record examples/demo/walkthrough.sh   # calls Jev once, about $0.05 (capped at $0.12), and keeps every answer
examples/demo/walkthrough.sh               # replays the kept answers: no network, no API key, the same results
```

**To watch it,** start the board before the walkthrough and open http://localhost:8077:

```bash
docker compose --profile demo up -d board
```

The board waits while the database is rebuilt, then shows the 300 issues being answered as they arrive. The guarantee appears after calibration, the counts with their intervals once labels are drawn at random, the checks after A5, the shadow version's verdict after the comparison, and the rows check turning to "shifted" in B2 ([the board](../../pgdocket/README.md#the-board)).

The answers recorded on 14 December 2026 (jev-1.14.0) are in `results/demo/recording.jsonl`: the walkthrough's 1,296 and, for B2, the 261 from #61's check (`results/fresh/recording.jsonl`). It holds keys and answers only, no issue text. The issues themselves are fetched once with `python -m jevbench.ghissues` into `data/raw/`, which stays out of the repository ([how](../../docs/phase1/kubernetes-triage.md); for the newer ones, [#61](../../docs/phase1/fresh-issues.md#reproduce)).

## What it shows (from the recorded run)

| Step | What you see |
| --- | --- |
| **A1. Check** 500 labelled issues | Calibration error 0.071 → 0.040. A cut at 0.73 auto-accepts 90.2 % at a guaranteed ≥ 90 % precision (92.5 % observed). *testing* is flagged: 7 of 11 right. Each SIG's count among 2,550 issues, with its interval: *node* 852 (746–957); *testing* 46 (12–103), by betting |
| **A2. Live** | 300 issues inserted at 10 a second are answered as they arrive and stored with their version (`docket.v_triage`) |
| **A3. Labels and a guarantee** | 200 labels: calibration error 0.041 → 0.026, and the `auto` column certified at ≥ 90 % precision. On all 300 live issues, 91.3 % of the auto-routed ones were right |
| **A4. Counts** | `pgdocket estimate`: each SIG's true count among the 300, with its interval; betting where labels are few |
| **A5. Checks** | `pgdocket drift`, on 101 issues from the last 30 days against 199 earlier: no shift. *node*'s share rose from 31 % to 43 % and *scheduling*'s fell from 23 % to 13 %, not enough on 101 issues (p = 0.1, where an alarm needs p < 0.012). `pgdocket audit`, on 20 accepted issues drawn at random: 17 right. Too few to show a fall below 90 % (e = 0.98, where an alarm needs 20); a fall to 80 % would show after about 126 |
| **B1. A shadow version** | Without the SIG descriptions, 3.0 % of answers change, against 0.5 % when the same version is asked again: 2.5 % [0.5, 5.0] are due to the change. Where the versions disagree, all 6 rows labelled: the old version right 3 times, the new one never. Accuracy −1.5 points [−3.5, 0.0], for 14 % fewer tokens. The verdict is "no clear difference", and the old version stays active |
| **B2. The stream shifts** | The 261 issues filed after jev-1.14's release (15 Oct–13 Dec, #61) arrive and are answered from the recording, with the shadow version retired. The free rows check alarms on the 134 issues of the last 30 days, against the 199 from before June: *cli* rose from 3.0 % to 14.9 % of answers (p = 0.00043, where an alarm needs p < 0.003). The maintainers' labels rose the same way (2.5 % → 13.4 %), so the issues changed, not the model, which agreed with them on 94.8 %. The audit stays quiet: 19 of the 20 newer issues drawn were right |

Replayed with no API key, every figure above comes out the same. Only a token average differs slightly (1,036 against 1,038 per row).

## Limits

- **The issues are public.** The model may have seen older ones in training. On issues newer than the model, it did at least as well ([#61](../../docs/phase1/fresh-issues.md)).
- **Replay repeats one run exactly,** the model's noise included. To measure that noise again, record a new run.
- **The audit's labels come from the SIG column.** They stand in for people labelling the drawn issues without seeing the model's answer.
- **Rows that steer the model** (an author who plants instructions) need live calls for new text: `pgdocket check --steer`, see [steering](../../docs/phase1/steering.md).
