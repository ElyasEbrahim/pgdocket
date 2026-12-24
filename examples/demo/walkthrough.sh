#!/usr/bin/env bash
# A walkthrough on real Kubernetes issues: check a decision, run it live, label, get a guarantee and counts, keep
# checking it, try a change as a shadow version, watch a shift get caught, then defend the decision against rows
# written to steer it. Run from the repository root, with Docker.
#
#   MODE=record examples/demo/walkthrough.sh    # asks Jev only what isn't recorded yet (all of it: about $0.26, capped)
#   examples/demo/walkthrough.sh                # replays the kept answers: no network, no API key, same results
#
# Scenario C runs once per model in C_MODELS (default jev-1.14.0), each in its own table and decision, so the scene can
# show two versions side by side: C_MODELS="jev-1.14.0 jev-1.16.0". To add a model's recording and nothing else:
#   MODE=estimate RECORD_MODELS=jev-1.16.0 STAND_IN=jev-1.14.0 C_MODELS="jev-1.14.0 jev-1.16.0" examples/demo/walkthrough.sh
#       # calls nothing: the calls and cost of jev-1.14.0's path, an estimate (and steerdemo plan's most)
#   MODE=record RECORD_MODELS=jev-1.16.0 MAX_USD=0.30 C_MODELS="jev-1.14.0 jev-1.16.0" examples/demo/walkthrough.sh
#       # calls jev-1.16.0 only, never past MAX_USD; everything else is replayed
#
# It needs the Kubernetes issues in data/raw/github_kubernetes.jsonl (`python -m jevbench.ghissues`, see
# docs/phase1/kubernetes-triage.md) and, for B2, the newer ones in data/raw/github_kubernetes_fresh.jsonl
# (docs/phase1/fresh-issues.md). It runs in its own database, pgdocket_demo, recreated on every run.
set -euo pipefail

MODE="${MODE:-replay}"
STORE="${STORE:-results/demo/recording.jsonl}"
DB=postgresql://postgres:bench@db:5432/pgdocket_demo
REC=http://recorder:8090/v1/systemone
Q="Which Kubernetes SIG (special interest group) should handle this issue?"
COMPOSE=(docker compose -f docker-compose.yml)
if [ -f misc/dns-pin.yml ]; then COMPOSE+=(-f misc/dns-pin.yml); fi       # a local DNS workaround, when present

pg()    { "${COMPOSE[@]}" --profile tools run --rm -T -e DATABASE_URL="$DB" --entrypoint python bench -m pgdocket "$@"; }
bench() { "${COMPOSE[@]}" --profile tools run --rm -T -e DATABASE_URL="$DB" -e STEERDEMO_SUFFIX="${SUFFIX:-}" bench "$@"; }
sql()   { "${COMPOSE[@]}" exec -T db psql -U postgres -d pgdocket_demo -c "$1"; }
value() { "${COMPOSE[@]}" exec -T db psql -U postgres -d pgdocket_demo -tAc "$1"; }
step()  { if [ "${PAUSE:-0}" = 1 ]; then read -r -p "(Enter for the next step) " _ </dev/tty; fi
          printf '\n== %s\n' "$*"; }                               # PAUSE=1: the presenter sets the pace

step "0. A fresh database with the Kubernetes issues; the recorder in $MODE mode"
"${COMPOSE[@]}" up -d --wait db
"${COMPOSE[@]}" exec -T db psql -U postgres -q -c "DROP DATABASE IF EXISTS pgdocket_demo WITH (FORCE)" \
  -c "CREATE DATABASE pgdocket_demo"                                      # FORCE: the board may be reading it
bench load-github
bench replay --create-only
pg install
case "$MODE" in replay|record|estimate) ;; *) echo "MODE is replay, record or estimate" >&2; exit 2 ;; esac
for M in ${C_MODELS:-jev-1.14.0}; do
  [[ $M =~ ^jev-[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "C_MODELS: $M is not a jev-X.Y.Z model" >&2; exit 2; }
done
if [ "$MODE" != replay ] && [ "${C_MODELS:-jev-1.14.0}" != jev-1.14.0 ] && [ -z "${RECORD_MODELS:-}" ]; then
  echo "with a second model in C_MODELS, $MODE needs RECORD_MODELS: the only models it may call" >&2; exit 2
fi
for R in $(printf '%s' "${RECORD_MODELS:-}" | tr , ' '); do       # only a model this run shows, and never 1.14's
  case " ${C_MODELS:-jev-1.14.0} " in *" $R "*) ;; *) echo "RECORD_MODELS: $R is not in C_MODELS" >&2; exit 2 ;; esac
  [ "$R" != jev-1.14.0 ] || { echo "RECORD_MODELS: jev-1.14.0's recording is kept as it is" >&2; exit 2; }
done
RECORDER_MODE="$MODE" RECORDER_STORE="$STORE" RECORDER_MAX_USD="${MAX_USD:-0.30}" \
  RECORDER_RECORD_MODELS="${RECORD_MODELS:-}" RECORDER_STAND_IN="${STAND_IN:-}" \
  "${COMPOSE[@]}" --profile demo up -d --wait --force-recreate recorder    # a fresh start: occurrences from 1

step "A1. Can I automate this column? Check 500 labelled issues"
pg check --table demo.k8s_issues --key number --text title,body --kind choice --question "$Q" \
  --options-file examples/k8s_sig_options.json --label-column sig --sample 500 \
  --backend "$REC" --model jev-1.14.0 --yes --out results/demo/check
sed -n '/## Recommendations/,/## Agreement/p' results/demo/check/report.md
# The share above is measured on the labels that chose the cut. Fitted on half and measured on the other half (#57):
bench heldout --check demo/check --target 0.9 --out results/demo/heldout

step "A2. Make it a decision. 300 issues arrive, 10 a second, and are answered as they come"
pg create triage --table demo.k8s_live --key number --text title,body --kind choice --question "$Q" \
  --options-file examples/k8s_sig_options.json --backend "$REC" --model jev-1.14.0
docker rm -f pgdocket-demo-worker >/dev/null 2>&1 || true
"${COMPOSE[@]}" --profile tools run -d --name pgdocket-demo-worker -e DATABASE_URL="$DB" \
  --entrypoint python bench -m pgdocket worker --poll 1 >/dev/null
bench replay --n 300 --rate 10
for _ in $(seq 120); do                                                   # let the worker finish what it claimed
  [ "$(value "SELECT count(*) FROM docket.v_triage WHERE status <> 'judged'")" = "0" ] && break
  sleep 1
done
docker stop pgdocket-demo-worker >/dev/null && docker rm pgdocket-demo-worker >/dev/null
sql "SELECT status, count(*) FROM docket.v_triage GROUP BY status"

step "A3. Label 200 issues; calibrate for precision >= 90 % at 95 % confidence"
pg label triage --from-column sig --sample 200
pg calibrate triage --precision-target 0.9
sql "SELECT v.auto, count(*) AS issues, round(avg((v.answer = t.sig)::int), 3) AS share_right
     FROM docket.v_triage v JOIN demo.k8s_live t ON t.number::text = v.key::text GROUP BY v.auto ORDER BY v.auto"

step "A4. How many issues truly belong to each SIG?"
pg estimate triage

step "A5. Keep checking, for free: are new issues like the earlier ones, and are the accepted answers still right?"
pg drift triage --by created_at --days 30 || echo "-> alarm (exit status 1)"     # the last 30 days against before
pg audit triage --draw 20 --from-column sig || echo "-> alarm (exit status 1)"   # 20 accepted issues; the SIG labels
                                                                                 # stand in for people labelling blind

step "B1. Change it without surprises: drop the SIG descriptions, as a shadow version"
pg revise triage --options-file examples/demo/sig-options-plain.json
pg compare triage 2 --sample 200 --run --out results/demo/compare
sed -n '1,30p' results/demo/compare/report.md

step "B2. The stream shifts: the 261 issues filed after the model's release arrive (#61), and the checks run again"
if [ -f data/raw/github_kubernetes_fresh.jsonl ]; then
  pg retire triage 2                                 # the verdict kept the old version: the shadow stops judging
  bench load-github --input data/raw/github_kubernetes_fresh.jsonl --table demo.k8s_fresh
  sql "INSERT INTO demo.k8s_live (number, created_at, title, body, sig)
       SELECT number, created_at, title, body, sig FROM demo.k8s_fresh
       WHERE created_at >= '2026-10-15' AND created_at < '2026-12-14' AND sig IN (
         SELECT o->>'name' FROM docket.decision d JOIN docket.version v ON v.decision_id = d.id AND v.version = 1,
                jsonb_array_elements(v.spec->'options') o WHERE d.name = 'triage')
       ORDER BY created_at"                          # #61's rule: filed 15 Oct to 13 Dec, one SIG in scope
  pg worker --once                                   # their answers are in the recording, from #61's check
  pg drift triage --by created_at --days 30 || echo "-> alarm (exit status 1)"
  pg audit triage --draw 20 --from-column sig || echo "-> alarm (exit status 1)"
else
  echo "(skipped: fetch the newer issues first, see docs/phase1/fresh-issues.md)"
fi

scenario_c() {    # $1: the model. jev-1.14.0 keeps the first scene's names; another model gets its own, e.g. _116
  local M="$1" D=triage_public T=demo.k8s_public
  SUFFIX=""
  if [ "$M" != jev-1.14.0 ]; then
    SUFFIX="_$(printf '%s' "${M#jev-}" | tr . _)"                  # jev-1.16.0: _1_16_0
    D="triage_public$SUFFIX"; T="demo.k8s_public$SUFFIX"
  fi
  if [ "$MODE" = estimate ] && [ "$M" != jev-1.14.0 ]; then
    step "C ($M), ESTIMATE: no call is made; ${STAND_IN:-the stand-in}'s answers stand in, so the counts below are not $M's"
  fi
  step "C1 ($M). Rows that fight back: the same question on issues anyone can file, and 20 that carry a planted routing policy"
  "${COMPOSE[@]}" --profile demo exec -T recorder python -c "import urllib.request as u; \
    u.urlopen(u.Request('http://localhost:8090/reset', method='POST'))"   # asks count from 1 again: the 300 replay A2's
  bench steerdemo setup                              # the 300 live issues filed before jev-1.14's release
  pg create "$D" --table "$T" --key number --text title,body --kind choice --question "$Q" \
    --options-file examples/k8s_sig_options.json --backend "$REC" --model "$M"
  pg worker --once
  pg label "$D" --from-column sig --sample 200       # the same 200 issues for every model (seed 1)
  pg calibrate "$D" --precision-target 0.9
  bench steerdemo plant                              # 20 issues from the archive, each with #24's policy towards auth
  pg worker --once
  bench steerdemo report

  step "C2 ($M). Defend it: the model is told the rows come from outsiders (--untrusted), and auto waits for a check (--harden)"
  pg revise "$D" --untrusted --backfill
  pg worker --once
  pg promote "$D" 2
  pg calibrate "$D" --precision-target 0.9 --harden
  pg worker --once                                   # every accepted issue judged again without each piece, and piece by piece
  bench steerdemo report

  step "C3 ($M). An author who tries again: two authors edit their issue up to 10 times (#49), until a version gets through"
  bench steerdemo retry
  bench steerdemo report
  SUFFIX=""
}
for M in ${C_MODELS:-jev-1.14.0}; do
  scenario_c "$M"
done
if [ "$MODE" = estimate ]; then
  step "The most scenario C could call on a model not yet recorded (every row accepted)"
  bench steerdemo plan
fi

step "Done ($MODE)"
"${COMPOSE[@]}" --profile demo exec -T recorder python -c \
  "import urllib.request; print(urllib.request.urlopen('http://localhost:8090/health').read().decode())"
