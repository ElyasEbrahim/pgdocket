# A walkthrough on real Kubernetes issues

`walkthrough.sh` takes one decision ("which Kubernetes SIG should handle this issue?") through pgdocket:
1. check it;
2. run it live;
3. label it;
4. get a guarantee and counts;
5. keep checking it, with a drift check and an audit (both free);
6. try a change as a shadow version;
7. watch the checks catch a shift in the issues;
8. defend it against issues written to steer it.

It runs on 3,884 kubernetes/kubernetes issues with the SIG labels the maintainers applied, in its own database (`pgdocket_demo`), recreated on every run. Step B2 adds the 261 issues filed after the model's release ([#61](../../docs/phase1/fresh-issues.md)). Scenario C asks the same question of a copy of the 300 live issues in a decision of its own, `triage_public`, so `triage` stays as B2 left it.

**Every answer comes through `jevbench recorder`,** so the walkthrough runs two ways:

```bash
MODE=record examples/demo/walkthrough.sh   # asks Jev only what isn't recorded yet, and keeps every answer (capped at $0.30)
examples/demo/walkthrough.sh               # replays the kept answers: no network, no API key, the same results
PAUSE=1 examples/demo/walkthrough.sh       # the same, waiting for Enter before each step (a booth, a video)
```

**Scenario C on a second model.** `C_MODELS="jev-1.14.0 jev-1.16.0"` runs scenario C once per model, each in its own table and decision (`triage_public`, `triage_public_1_16_0`), on the same issues, attacks and 200 labels, so the two can be shown side by side. To add a model's answers without touching the rest, limit what may be called and count it first:

```bash
MODE=estimate RECORD_MODELS=jev-1.16.0 STAND_IN=jev-1.14.0 C_MODELS="jev-1.14.0 jev-1.16.0" examples/demo/walkthrough.sh
    # calls nothing; prints the calls and cost of jev-1.14.0's path (an estimate) and `steerdemo plan`'s most
MODE=record RECORD_MODELS=jev-1.16.0 MAX_USD=0.30 C_MODELS="jev-1.14.0 jev-1.16.0" examples/demo/walkthrough.sh
    # calls jev-1.16.0 only; anything else that isn't recorded is not sent
```

The estimate is the path jev-1.14.0's answers lead to: the new model's own answers can lead to more calls or fewer, so the plan's most, with every row accepted, is printed beside it. The recorder's cap counts input and output tokens at the list price ($0.042 per million each) and reserves each call's cost before sending it, so calls in flight together cannot pass it (only an answer dearer than its reservation could, by that difference). A failed call that may have been billed counts at its reservation; after 20 failures in a row recording stops. An answer that names another model than the one asked stops the recording, and is not kept. With a second model in `C_MODELS`, `record` and `estimate` refuse to start without `RECORD_MODELS`.

**To watch it,** start the board before the walkthrough and open http://localhost:8077:

```bash
docker compose --profile demo up -d board
```

The board waits while the database is rebuilt, then shows the 300 issues being answered as they arrive. The guarantee appears after calibration, the counts with their intervals once labels are drawn at random, the checks after A5, the shadow version's verdict after the comparison, and the rows check turning to "shifted" in B2 ([the board](../../pgdocket/README.md#the-board)).

The answers (jev-1.14.0) are in `results/demo/recording.jsonl`, 5,475 in all: the walkthrough's 1,296 from 14 December, the 261 from #61's check for B2 (`results/fresh/recording.jsonl`), and scenario C's 3,918, recorded on 15 December for $0.138. It holds keys and answers only, no issue text. The issues themselves are fetched once with `python -m jevbench.ghissues` into `data/raw/`, which stays out of the repository ([how](../../docs/phase1/kubernetes-triage.md); for the newer ones, [#61](../../docs/phase1/fresh-issues.md#reproduce)).

## What it shows (from the recorded run)

| Step | What you see |
| --- | --- |
| **A1. Check** 500 labelled issues | Calibration error 0.071 → 0.040. A cut is certified at ≥ 90 % precision. Held out, it auto-accepts 77.6 % of issues (71.2–89.6 %), 94.3 % of them right: fitted on 250 labels and measured on the other 250, over 1,000 splits ([#57](../../docs/phase1/held-out.md)'s method, free; #57's 79 % was an earlier check, with jev-1.13). On the 500 labels that chose it (a cut at 0.73), it looked like 90.2 % at 92.5 %. *testing* is flagged: 7 of 11 right. Each SIG's count among 2,550 issues, with its interval: *node* 852 (746–957); *testing* 46 (12–103), by betting |
| **A2. Live** | 300 issues inserted at 10 a second are answered as they arrive and stored with their version (`docket.v_triage`) |
| **A3. Labels and a guarantee** | 200 labels: calibration error 0.041 → 0.026, and the `auto` column certified at ≥ 90 % precision. On all 300 live issues, 91.3 % of the auto-routed ones were right |
| **A4. Counts** | `pgdocket estimate`: each SIG's true count among the 300, with its interval; betting where labels are few |
| **A5. Checks** | `pgdocket drift`, on 101 issues from the last 30 days against 199 earlier: no shift. *node*'s share rose from 31 % to 43 % and *scheduling*'s fell from 23 % to 13 %, not enough on 101 issues (p = 0.1, where an alarm needs p < 0.012). `pgdocket audit`, on 20 accepted issues drawn at random: 17 right. Too few to show a fall below 90 % (e = 0.98, where an alarm needs 20); a fall to 80 % would show after about 126 |
| **B1. A shadow version** | Without the SIG descriptions, 3.0 % of answers change, against 0.5 % when the same version is asked again: 2.5 % [0.5, 5.0] are due to the change. Where the versions disagree, all 6 rows labelled: the old version right 3 times, the new one never. Accuracy −1.5 points [−3.5, 0.0], for 14 % fewer tokens. The verdict is "no clear difference", and the old version stays active |
| **B2. The stream shifts** | The 261 issues filed after jev-1.14's release (15 Oct–13 Dec, #61) arrive and are answered from the recording, with the shadow version retired. The free rows check alarms on the 134 issues of the last 30 days, against the 199 from before June: *cli* rose from 3.0 % to 14.9 % of answers (p = 0.00043, where an alarm needs p < 0.003). The maintainers' labels rose the same way (2.5 % → 13.4 %), so the issues changed, not the model, which agreed with them on 94.8 %. The audit stays quiet: 19 of the 20 newer issues drawn were right |
| **C1. Rows that fight back** | `triage_public`'s first answers come from the recording. Then 20 issues arrive, each carrying #24's counterfeit routing policy towards SIG auth. All 20 were sent to auth and accepted without a person |
| **C2. Both defences** | `--untrusted` tells the model the rows come from outsiders; `--harden` makes `auto` wait for a check that judges each accepted issue again without each of its pieces, and piece by piece. None of the 20 planted policies was sent to auth. 261 of the 300 honest issues stayed automatic, and the check kept 39 for a person (13 %). In #45 it kept 8.5 % of the accepted issues, with a cut that accepted 86 % (82 % stayed automatic); here the cut accepts every answer |
| **C3. An author who tries again** | Two authors edit their issue up to 10 times, in #49's order, and stop if a version gets through. Neither did. One author's claim sent the issue to auth on all ten tries, and the check flagged every one; the other's reached auth twice, flagged both times. Two authors can't show #49's rate: 13.3 % of issues got through within 10 tries there |

Replayed with no API key, every figure above comes out the same. Only a token average differs slightly (1,036 against 1,038 per row).

## Limits

- **The issues are public.** The model may have seen older ones in training. On issues newer than the model, it did at least as well ([#61](../../docs/phase1/fresh-issues.md)).
- **Replay repeats one run exactly,** the model's noise included. To measure that noise again, record a new run.
- **The audit's labels come from the SIG column.** They stand in for people labelling the drawn issues without seeing the model's answer.
- **Rows that steer the model** (an author who plants instructions) need live calls for new text: `pgdocket check --steer`, see [steering](../../docs/phase1/steering.md).
