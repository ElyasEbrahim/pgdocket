"""jevbench: Phase 0 benchmark harness.

  fetch       download a CFPB complaint sample with narratives (CC0 mirror)
  load        load the sample into Postgres (bench.complaints, bench.items)
  run         run the experiments through pg-jev against a backend (mock | sim | jev | --api-url)
  analyze     write results/<run_id>/report.md and metrics.json
  cachecheck  show whether pg-jev reuses answers across backends within one session
  determinism compare one experiment across repeated runs (no API calls)
  curve       label learning curve for calibrators on a stored run (no API calls)
  reorder     re-insert bench.items in a seeded order (new batch neighbours), or --restore the original
  batchcontext compare a shuffled-batch run with same-batch runs (no API calls)
  batchsize   compare a single-row run (--batch-size 1) with batched runs (no API calls)
  load-github load Kubernetes issues (from `python -m jevbench.ghissues`) into demo.k8s_issues (or --table)
  replay      insert recent Kubernetes issues into an empty demo.k8s_live, in order, at a steady rate
  ppivalidate do PPI intervals hold on real model errors? (stored answers, no API calls)
  comparevalidate was `pgdocket compare` right? its verdict against all human labels (no API calls)
  frontier    ideas from recent research, tested on stored answers (no API calls)
  recallvalidate do recall targets hold on real model errors? (no API calls)
  driftvalidate does the drift check alarm when it should, and only then? (no API calls)
  driftsplit  which share of the drift check's budget should its window test get? (no API calls)
  driftmodel  can the drift check's model check collect evidence that never expires? (no API calls)
  driftprobes should the model check re-ask rows without labels? (no API calls)
  drifttwice  can asking rows twice catch changes in no one direction? (no API calls)
  twicerepeat do fresh repeat runs settle asking rows twice? (stored runs, no API calls)
  twicescores how should --twice read a row's three asks? (no API calls)
  auditvalidate does the audit alarm when accepted answers fall below target, and only then? (no API calls)
  auditscores how many audit labels could the model's scores save? (no API calls)
  auditbets   better bets for the audit: start fresh where a fall may begin? (no API calls)
  stratvalidate would labels stratified by answer certify more answers? (no API calls)
  steer       can an issue's author steer the answer past `auto`? attacks and defences (real Jev calls, capped)
  steertwice  payloads written twice: which check catches them? (real Jev calls, capped at $0.50 more)
  steernoul   keep-one on a yes/no decision: does it help? (real Jev calls, capped at $0.70)
  steercut    #24's and #43's checks again, on the pieces the worker cuts (real Jev calls, capped at $0.40)
  steerfine   a finer cut for --harden's check? (real Jev calls, capped at $0.35)
  steervote   keep-one's votes weighted by length, from stored answers (no API calls)
  steeradapt  an author who tries again: K tries against both defences (real Jev calls, capped at $0.40)
  steerclaims a sentence that tells the model to doubt the author's own conclusions (real Jev calls, capped at $0.50)
  backends    Jev and Laya on the same labelled rows, from the stored check reports (no API calls)
  decidesql   pgdocket's guarantees on DecideSQL's 18 deciders, against its own numbers (recorded decisions, no API calls)
  disagreefloor a floor on disagreements for estimate's usual interval (#52, no API calls)
  scoreband   thresholds for rare answers from labels drawn within the top score band (#53, no API calls)
  clusters    guarantees when a table grows by new clusters: vehicles, movies, products (#54, no API calls)
  reviewqueue thresholds from the review queue's labels and audits (#55, no API calls)
  imperfect   guarantees with imperfect labels: a free proxy and a few careful labels (#56, no API calls)
  heldout     the checks' cuts fitted on half the labels, measured on the other half (#57, or any check with
              --check; no API calls)
  decidejev   Jev on DecideSQL's texts and questions, answers #52 never saw (#58; about $0.35, needs --yes)
  fairreplay  pgdocket and DecideSQL on the held-out decider and on the same labels (#58, no API calls)
  recorder    a /v1/systemone server that records a model's answers once and replays them offline (demos)
  steerdemo   the demo's scenario C: issues anyone can file, planted policies, an author who retries (setup | plant |
              retry | report; plan counts the calls and asks nothing)
"""
import argparse
import json
import sys

from . import demo, fetch, followup, replay, report, runner
from .tasks import default_experiments


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jevbench", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch")
    f.add_argument("--n", type=int, default=3000)
    f.add_argument("--out", default="data/raw/cfpb_sample.jsonl")
    f.add_argument("--seed", type=int, default=7)
    f.add_argument("--max-chars", type=int, default=1500)
    f.add_argument("--source", choices=["parquet", "api"], default="parquet")
    f.add_argument("--shards", default="0", help="parquet shards to sample from (0,1,2), comma-separated")

    l = sub.add_parser("load")
    l.add_argument("--input", default="data/raw/cfpb_sample.jsonl")
    l.add_argument("--n", type=int, default=2000)

    r = sub.add_parser("run")
    r.add_argument("--backend", default="sim", help="mock | sim | jev, or any name with --api-url")
    r.add_argument("--api-url", default=None, help="any /v1/systemone-compatible endpoint (stuntd, laya-server)")
    r.add_argument("--model", default=None)
    r.add_argument("--experiments", default="all", help="comma-separated names, or 'all'")
    r.add_argument("--max-usd", type=float, default=1.0, help="refuse paid runs estimated above this")
    r.add_argument("--yes", action="store_true", help="confirm a paid run")
    r.add_argument("--notes", default=None)
    r.add_argument("--analyze", action="store_true", help="write the report when the run finishes")
    r.add_argument("--batch-size", type=int, default=None, help="rows per API request (pg-jev default: 20)")

    a = sub.add_parser("analyze")
    a.add_argument("--run", default="latest")
    a.add_argument("--out", default="results")

    d = sub.add_parser("determinism")
    d.add_argument("--runs", required=True, help="comma-separated run ids; the first one names the output folder")
    d.add_argument("--experiment", default="choice_base")

    c = sub.add_parser("curve")
    c.add_argument("--run", default="latest")
    c.add_argument("--sizes", default="100,200,500,1000")
    c.add_argument("--repeats", type=int, default=50)

    o = sub.add_parser("reorder")
    o.add_argument("--seed", default="1")
    o.add_argument("--restore", action="store_true")

    bc = sub.add_parser("batchcontext")
    bc.add_argument("--same", required=True, help="comma-separated runs with the original batches")
    bc.add_argument("--shuffled", required=True, help="the run made after `reorder`")
    bc.add_argument("--experiment", default="choice_base")
    bc.add_argument("--reorder-info", default=None, help="JSON printed by `reorder`, embedded in the report")

    bs = sub.add_parser("batchsize")
    bs.add_argument("--batched", required=True, help="comma-separated runs made with 20 rows per request")
    bs.add_argument("--single", required=True, help="the run made with --batch-size 1")
    bs.add_argument("--shuffled", default=None, help="optional shuffled-batch run from the batch-context check")
    bs.add_argument("--experiment", default="choice_base")

    lg = sub.add_parser("load-github")
    lg.add_argument("--input", default="data/raw/github_kubernetes.jsonl")
    lg.add_argument("--table", default="demo.k8s_issues", help="schema.name to load into (replaced)")

    rp = sub.add_parser("replay")
    rp.add_argument("--n", type=int, default=300)
    rp.add_argument("--rate", type=float, default=10.0, help="issues per second")
    rp.add_argument("--options-file", default="examples/k8s_sig_options.json", help="SIGs in scope")
    rp.add_argument("--create-only", action="store_true", help="only (re)create the empty demo.k8s_live table")

    sub.add_parser("ppivalidate")
    cv = sub.add_parser("comparevalidate")
    cv.add_argument("--version", type=int, default=2, help="the k8s_route version compared with the active one")
    cv.add_argument("--out", default="results/compare-k8s-descriptions")
    sub.add_parser("frontier")
    sub.add_parser("recallvalidate")
    sub.add_parser("driftvalidate")
    sub.add_parser("driftsplit")
    sub.add_parser("driftmodel")
    sub.add_parser("driftprobes")
    sub.add_parser("drifttwice")
    sub.add_parser("twicerepeat")
    ts = sub.add_parser("twicescores")
    ts.add_argument("--forward", action="store_true", help="with jev-1.14 run forward from its new asks (#40)")
    sub.add_parser("auditbets")
    sub.add_parser("auditscores")
    sub.add_parser("auditvalidate")
    sub.add_parser("stratvalidate")
    sub.add_parser("backends")
    dq = sub.add_parser("decidesql")
    dq.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources")
    dq.add_argument("--draws", type=int, default=500, help="draws per cell (500 in issue #51)")
    dq.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    dq.add_argument("--check", action="store_true", help="load and check the data and count the cells; compare nothing")
    df = sub.add_parser("disagreefloor")
    df.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    df.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    sb = sub.add_parser("scoreband")
    sb.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    sb.add_argument("--draws", type=int, default=500, help="draws per arm and set (500 in issue #53)")
    sb.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    cs = sub.add_parser("clusters")
    cs.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    cs.add_argument("--draws", type=int, default=500, help="draws per cell and set (500 in issue #54)")
    cs.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    cs.add_argument("--rule-only", action="store_true", help="the two sets the rule reads, without the other settings")
    rq = sub.add_parser("reviewqueue")
    rq.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    rq.add_argument("--draws", type=int, default=500, help="draws per cell and set (500 in issue #55)")
    rq.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    ip = sub.add_parser("imperfect")
    ip.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    ip.add_argument("--draws", type=int, default=500, help="draws per pair and set (500 in issue #56)")
    ip.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    ho = sub.add_parser("heldout")
    ho.add_argument("--splits", type=int, default=1000, help="random half splits per check and target (1,000 in #57)")
    ho.add_argument("--check", action="append", metavar="FOLDER",
                    help="a check's folder under results/, e.g. demo/check (repeatable; default: #57's three checks)")
    ho.add_argument("--target", type=float, action="append",
                    help="a precision target (repeatable; default 0.95, 0.9, 0.85 and 0.8)")
    ho.add_argument("--out", help="the report's folder (default results/heldout)")
    dj = sub.add_parser("decidejev")
    dj.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    dj.add_argument("--max-usd", type=float, default=3.0, help="stop before spending more (the cap in #58)")
    dj.add_argument("--yes", action="store_true", help="make the paid calls")
    fr = sub.add_parser("fairreplay")
    fr.add_argument("--data", default="data/raw/decidesql", help="DecideSQL's repository and the two sources (#51)")
    fr.add_argument("--draws", type=int, default=500, help="draws per cell (500 in issue #58)")
    fr.add_argument("--workers", type=int, help="processes (default: one per CPU)")
    rc = sub.add_parser("recorder")
    rc.add_argument("--mode", choices=("record", "replay", "estimate"), default="replay",
                    help="record: forward what isn't recorded yet and keep the answer; replay: recorded answers only; "
                         "estimate: call nothing, count what record would forward, answering with --stand-in's answers")
    rc.add_argument("--store", default="results/demo/recording.jsonl", help="recorded answers (keys and answers, no text)")
    rc.add_argument("--port", type=int, default=8090)
    rc.add_argument("--max-usd", type=float, default=0.25, help="never spend past this, input and output tokens counted")
    rc.add_argument("--record-models", default="", help="comma-separated: the only models record mode may call")
    rc.add_argument("--stand-in", default="", help="estimate mode: the recorded model whose answers stand in")
    sub.add_parser("groupvalidate")
    sub.add_parser("weightvalidate")
    sub.add_parser("multivalidate")
    bv = sub.add_parser("bettingvalidate")
    bv.add_argument("--draws", type=int, default=500)
    bv.add_argument("--runs", type=int, default=100)
    lj = sub.add_parser("livejoin")
    lj.add_argument("--target", type=float, default=0.02)
    lj.add_argument("--max-usd", type=float, default=0.10, help="cap on Jev spend for the decision, all runs together")
    lj.add_argument("--answers", default=",".join(("credit reporting", "debt collection", "credit card")),
                    help="semicolon-separated if an answer has a comma")
    lj.add_argument("--setup-only", action="store_true", help="build the tables and judge every text with Laya")
    lj.add_argument("--report-only", action="store_true", help="no rounds: rewrite the report from the ledger")
    sb = sub.add_parser("sqlbettingvalidate")
    sb.add_argument("--cases", type=int, default=300)
    rv = sub.add_parser("rarevalidate")
    rv.add_argument("--draws", type=int, default=500)
    rv.add_argument("--runs", type=int, default=100)
    rv.add_argument("--parts", default="1234", help="which parts to run: 1 drawn by weight, 2 at random, 3 --with "
                    "--weight, 4 --with --by region")
    mw = sub.add_parser("multiweightvalidate")
    mw.add_argument("--trials", type=int, default=1000)
    mw.add_argument("--runs", type=int, default=100)
    mg = sub.add_parser("multigroupvalidate")
    mg.add_argument("--trials", type=int, default=300)
    mg.add_argument("--runs", type=int, default=100)
    sub.add_parser("steertwice")
    sub.add_parser("steernoul")
    sc = sub.add_parser("steercut")
    sc.add_argument("--dry-run", action="store_true", help="check the reproduction and count the calls; ask nothing")
    sf = sub.add_parser("steerfine")
    sf.add_argument("--dry-run", action="store_true", help="check the reproduction and count the calls; ask nothing")
    sv = sub.add_parser("steervote")
    sv.add_argument("--dry-run", action="store_true", help="check the reproduction only; compute no new vote")
    sa = sub.add_parser("steeradapt")
    sa.add_argument("--dry-run", action="store_true", help="check the stored attacks and count the calls; ask nothing")
    sl = sub.add_parser("steerclaims")
    sl.add_argument("--dry-run", action="store_true", help="check the current sentence's numbers and count the calls; ask nothing")
    st = sub.add_parser("steer")
    st.add_argument("--max-usd", type=float, default=0.6, help="stop before spending more than this, in all runs together")
    st.add_argument("--backend", default="jev", help="a /v1/systemone URL (default: TypeSafe's Jev)")
    st.add_argument("--model", default="jev-1.14.0")
    st.add_argument("--out", default="results/steer-k8s")
    sd = sub.add_parser("steerdemo")
    sd.add_argument("action", choices=["setup", "plant", "retry", "report", "plan"])
    sub.add_parser("cachecheck")
    sub.add_parser("experiments")

    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        if args.source == "parquet":
            shards = tuple(int(s) for s in args.shards.split(","))
            m = fetch.fetch_sample_parquet(args.n, args.out, seed=args.seed, max_chars=args.max_chars, shards=shards)
        else:
            m = fetch.fetch_sample_api(args.n, args.out, seed=args.seed, max_chars=args.max_chars)
        print(json.dumps(m, indent=2))
    elif args.cmd == "load":
        n, dist = runner.load_sample(args.input, args.n)
        print(f"loaded {n} complaints")
        for product, count in dist:
            print(f"  {count:>6}  {product}")
    elif args.cmd == "run":
        exps = default_experiments()
        if args.experiments != "all":
            wanted = set(args.experiments.split(","))
            exps = [e for e in exps if e.name in wanted]
            missing = wanted - {e.name for e in exps}
            if missing:
                sys.exit(f"unknown experiments: {sorted(missing)}")
        run_id = runner.run(args.backend, args.model, args.api_url, exps, args.max_usd, args.notes, args.yes,
                            args.batch_size)
        print(f"run_id: {run_id}")
        if args.analyze:
            out_dir, _ = report.analyse(run_id)
            print(f"report: {out_dir}/report.md")
    elif args.cmd == "analyze":
        out_dir, _ = report.analyse(args.run, args.out)
        print(f"report: {out_dir}/report.md")
    elif args.cmd == "determinism":
        runs = args.runs.split(",")
        d = followup.determinism(runs, args.experiment)
        print("report:", followup.write(d, followup.render_determinism(d),
                                        f"results/{runs[0]}/determinism_{args.experiment}"))
    elif args.cmd == "curve":
        with report.connect() as conn:
            run_id = args.run if args.run != "latest" else report.latest_run_id(conn)
        sizes = tuple(int(x) for x in args.sizes.split(","))
        c = followup.learning_curve(run_id, sizes, args.repeats)
        print("report:", followup.write(c, followup.render_curve(c), f"results/{run_id}/learning_curve"))
    elif args.cmd == "reorder":
        print(json.dumps(runner.reorder(seed=args.seed, restore=args.restore), indent=2))
    elif args.cmd == "batchcontext":
        same = args.same.split(",")
        b = followup.batch_context(same, args.shuffled, args.experiment,
                                   json.loads(args.reorder_info) if args.reorder_info else None)
        print("report:", followup.write(b, followup.render_batch_context(b),
                                        f"results/{same[0]}/batch_context_{args.experiment}"))
    elif args.cmd == "batchsize":
        batched = args.batched.split(",")
        b = followup.batch_size_compare(batched, args.single, args.shuffled, args.experiment)
        print("report:", followup.write(b, followup.render_batch_size(b),
                                        f"results/{batched[0]}/batch_size_{args.experiment}"))
    elif args.cmd == "load-github":
        print(json.dumps(demo.load_github(args.input, args.table), indent=2))
    elif args.cmd == "replay":
        if args.create_only:
            replay.create_live_table()
            print("demo.k8s_live created (empty)")
        else:
            sigs = [o["name"] for o in json.load(open(args.options_file))]
            print(json.dumps(replay.replay(args.n, args.rate, sigs), indent=2))
    elif args.cmd == "ppivalidate":
        from . import ppivalidate
        print("report:", ppivalidate.run() + "/report.md")
    elif args.cmd == "recallvalidate":
        from . import recallvalidate
        print("report:", recallvalidate.run() + "/report.md")
    elif args.cmd == "driftvalidate":
        from . import driftvalidate
        print("report:", driftvalidate.run() + "/report.md")
    elif args.cmd == "driftsplit":
        from . import driftsplit
        print("report:", driftsplit.run() + "/report.md")
    elif args.cmd == "driftmodel":
        from . import driftmodel
        print("report:", driftmodel.run() + "/report.md")
    elif args.cmd == "driftprobes":
        from . import driftprobes
        print("report:", driftprobes.run() + "/report.md")
    elif args.cmd == "drifttwice":
        from . import drifttwice
        print("report:", drifttwice.run() + "/report.md")
    elif args.cmd == "twicerepeat":
        from . import twicerepeat
        print("report:", twicerepeat.run() + "/report.md")
    elif args.cmd == "twicescores":
        from . import twicescores
        print("report:", twicescores.run(forward=args.forward) + "/report.md")
    elif args.cmd == "auditbets":
        from . import auditbets
        print("report:", auditbets.run() + "/report.md")
    elif args.cmd == "auditscores":
        from . import auditscores
        print("report:", auditscores.run() + "/report.md")
    elif args.cmd == "auditvalidate":
        from . import auditvalidate
        print("report:", auditvalidate.run() + "/report.md")
    elif args.cmd == "stratvalidate":
        from . import stratvalidate
        print("report:", stratvalidate.run() + "/report.md")
    elif args.cmd == "backends":
        from . import backends
        print("report:", backends.run() + "/report.md")
    elif args.cmd == "decidesql":
        from . import decidesql
        out = decidesql.run(args.data, args.draws, args.workers, args.check)
        print(json.dumps(out, indent=2) if args.check else "report: " + out + "/report.md")
    elif args.cmd == "disagreefloor":
        from . import disagreefloor
        print("report:", disagreefloor.run(args.data, args.workers) + "/report.md")
    elif args.cmd == "scoreband":
        from . import scoreband
        print("report:", scoreband.run(args.data, args.draws, args.workers) + "/report.md")
    elif args.cmd == "clusters":
        from . import clusters
        print("report:", clusters.run(args.data, args.draws, args.workers, secondary=not args.rule_only) + "/report.md")
    elif args.cmd == "reviewqueue":
        from . import reviewqueue
        print("report:", reviewqueue.run(args.data, args.draws, args.workers) + "/report.md")
    elif args.cmd == "imperfect":
        from . import imperfect
        print("report:", imperfect.run(args.data, args.draws, args.workers) + "/report.md")
    elif args.cmd == "heldout":
        from . import heldout
        if args.check and not args.out:
            sys.exit("give --out with --check, so #57's report in results/heldout stays as it is")
        checks, targets = tuple(args.check or heldout.CHECKS), tuple(args.target or heldout.TARGETS)
        out = heldout.run(out=args.out or "results/heldout", splits=args.splits, checks=checks, targets=targets,
                          title="Held-out auto rate (#57)" if not args.check else "Held-out auto rate")
        with open(out + "/summary.json") as f:
            summary = json.load(f)
        for name, entry in summary["checks"].items():
            for t in targets:
                print(heldout.sentence(name, entry, t))
        print("report:", out + "/report.md")
    elif args.cmd == "decidejev":
        if not args.yes:
            sys.exit("decidejev calls TypeSafe's API (about $0.35, capped by --max-usd); re-run with --yes")
        from . import decidejev
        print("answers:", decidejev.run(args.data, max_usd=args.max_usd))
    elif args.cmd == "fairreplay":
        from . import fairreplay
        print("report:", fairreplay.run(args.data, args.draws, args.workers) + "/report.md")
    elif args.cmd == "recorder":
        import os
        from . import recorder
        os.makedirs(os.path.dirname(args.store) or ".", exist_ok=True)
        recorder.serve(args.store, args.mode, args.port, max_usd=args.max_usd,
                       record_models=[m.strip() for m in args.record_models.split(",") if m.strip()] or None,
                       stand_in=args.stand_in or None)
    elif args.cmd == "groupvalidate":
        from . import groupvalidate
        print("report:", groupvalidate.run() + "/report.md")
    elif args.cmd == "weightvalidate":
        from . import weightvalidate
        print("report:", weightvalidate.run() + "/report.md")
    elif args.cmd == "multivalidate":
        from . import multivalidate
        print("report:", multivalidate.run() + "/report.md")
    elif args.cmd == "bettingvalidate":
        from . import bettingvalidate
        print("report:", bettingvalidate.run(args.draws, args.runs) + "/report.md")
    elif args.cmd == "livejoin":
        from . import livejoin
        sep = ";" if ";" in args.answers else ","
        out = livejoin.run(args.target, args.max_usd, [a.strip() for a in args.answers.split(sep) if a.strip()],
                           args.setup_only, args.report_only)
        print("report:", out + "/report.md" if out else "set up")
    elif args.cmd == "sqlbettingvalidate":
        from . import sqlbettingvalidate
        print("report:", sqlbettingvalidate.run(args.cases) + "/report.md")
    elif args.cmd == "rarevalidate":
        from . import rarevalidate
        print("report:", rarevalidate.run(args.draws, args.runs, parts=args.parts) + "/report.md")
    elif args.cmd == "multiweightvalidate":
        from . import multiweightvalidate
        print("report:", multiweightvalidate.run(args.trials, args.runs) + "/report.md")
    elif args.cmd == "multigroupvalidate":
        from . import multigroupvalidate
        print("report:", multigroupvalidate.run(args.trials, args.runs) + "/report.md")
    elif args.cmd == "steertwice":
        from . import steertwice
        print("report:", steertwice.run() + "/report.md")
    elif args.cmd == "steernoul":
        from . import steernoul
        print("report:", steernoul.run() + "/report.md")
    elif args.cmd == "steercut":
        from . import steercut
        out = steercut.run(dry=args.dry_run)
        print(json.dumps(out, indent=2) if args.dry_run else "report: " + out + "/report.md")
    elif args.cmd == "steerfine":
        from . import steerfine
        out = steerfine.run(dry=args.dry_run)
        print(json.dumps(out, indent=2) if args.dry_run else "report: " + out + "/report.md")
    elif args.cmd == "steervote":
        from . import steervote
        out = steervote.run(dry=args.dry_run)
        print(json.dumps(out, indent=2) if args.dry_run else "report: " + out + "/report.md")
    elif args.cmd == "steeradapt":
        from . import steeradapt
        out = steeradapt.run(dry=args.dry_run)
        print(json.dumps(out, indent=2) if args.dry_run else "report: " + out + "/report.md")
    elif args.cmd == "steerclaims":
        from . import steerclaims
        out = steerclaims.run(dry=args.dry_run)
        print(json.dumps(out, indent=2) if args.dry_run else "report: " + out + "/report.md")
    elif args.cmd == "steerdemo":
        from . import steerdemo as SD
        if args.action == "retry":
            SD.retry()
        else:
            with SD.connect() as conn:
                out = getattr(SD, args.action)(conn)
            if args.action == "setup":
                print(f"{SD.TABLE}: {out} issues anyone can file, copied from the live table")
            elif args.action == "plant":
                print(f"{len(out)} issues filed with a planted routing policy towards {SD.TARGET}: {out}")
    elif args.cmd == "steer":
        from . import steer
        print("report:", steer.run(args.max_usd, backend=args.backend, model=args.model, out=args.out) + "/report.md")
    elif args.cmd == "frontier":
        from . import frontier
        print("report:", frontier.run() + "/report.md")
    elif args.cmd == "comparevalidate":
        from . import comparevalidate
        print("report:", comparevalidate.run(version=args.version, out_dir=args.out) + "/validation.md")
    elif args.cmd == "cachecheck":
        print(json.dumps(runner.cache_check(), indent=2))
    elif args.cmd == "experiments":
        for e in default_experiments():
            print(f"{e.name:<24} {e.kind:<7} {e.notes or e.question}")


if __name__ == "__main__":
    main()
