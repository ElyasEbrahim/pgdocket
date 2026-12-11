"""Guarantees with imperfect labels: a free proxy and a few careful labels (#56, no API calls)

ADR 0003 makes people's labels the oracle: a threshold is certified against the labels it was given. DecideSQL's data
(#51) carries two labels on the same rows: the data's own (complaint-form fields, critics' verdicts, star ratings), free
with the data, and the strict text reference (what the text says, read by two LLMs and settled by a third), which plays
the careful labeller. They disagree: on movie reviews the critic's verdict is yes on 65.8 % of reviews, the text
reference on 50.9 %.

One draw, on the 130 pairs of question and model whose rows carry both labels: 200 rows at random from those rows.
- P: `calibrate` on their careful labels (pgdocket as today, with careful labels).
- F: `calibrate` on their free labels, as if they were careful.
- PP200: the free label plays the model's answer in prediction-powered inference. For each of calibrate's candidates, the
  share of careful yeses among the rows at or above it is bounded below by the interval `estimate` gives (PPI++ above
  its floors, betting below them) at one-sided 95 %, from the careful labels there and the free labels of every row
  there; calibrate's fixed sequence, starting at 58 careful labels at or above the candidate.
- PP100: the same with the first 100 careful labels.
A miss: the pair's rows at or above the threshold are below 90 % precision by the careful labels.

The rule, fixed in issue #56 before any decision was compared with a label in this study:
1. F's guarantee holds against the careful labels if, on both sets (selection, confirmation), its precision misses
   average at most 5 % and no pair misses significantly more than 5 % (one-sided exact binomial test at 0.05 / 130).
   Otherwise the docs say a threshold holds against the labels it was certified on, not against better ones.
2. PP200 is valid if it passes the same test on both sets; built if valid and it accepts at least a tenth more rows than
   P, averaged over the pairs and both sets; otherwise examined, not built.
Reported either way: PP100 against P; by domain and question; counts (`estimate` with the free labels as careful, and
with the careful labels and the free labels as the model's answers); the other direction (the text reference free, the
data's labels careful).
"""
import csv
import json
import os
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pgdocket import betting, calibration
from pgdocket import estimate as E

from . import decidesql as DS
from .clusters import precision_candidates

OUT = "results/imperfect-labels"
N_LABELS = 200
HALF = 100
DRAWS = 500
TARGET, ALPHA = 0.90, 0.05
PAIRS = 130                    # the Bonferroni divisor, fixed in the issue
ARMS = ("P", "F", "PP200", "PP100")
SETS = ("selection", "confirmation")
STREAM = {("text", "selection"): 110, ("text", "confirmation"): 115, ("data", "selection"): 120}
CAREFUL = {"text": "text", "data": "data"}     # the direction is named by which reference is careful
FREE = {"text": "data", "data": "text"}


def pairs(cells):
    """The pairs of question and model with both references, on the items that carry both: P(yes) and both labels."""
    by = defaultdict(dict)
    for c in cells:
        by[(c["domain"], c["atom"], c["decider"])][c["ref"]] = c
    out = []
    for (domain, atom, decider), v in sorted(by.items()):
        if "data" not in v or "text" not in v:
            continue
        d, t = v["data"], v["text"]
        where = {i: j for j, i in enumerate(t["ids"])}
        both = [(j, where[i]) for j, i in enumerate(d["ids"]) if i in where]
        a, b = np.array([x for x, _ in both], int), np.array([y for _, y in both], int)
        if not np.array_equal(d["p"][a], t["p"][b]):
            raise ValueError(f"{domain}/{atom}/{decider}: the two cells disagree on the model's scores")
        out.append({"domain": domain, "atom": atom, "decider": decider, "family": d["family"], "p": d["p"][a],
                    "data": d["y"][a].astype(int), "text": t["y"][b].astype(int)})
    return out


# ============================================================================== the bound


def pp_lower(p, careful, free, lab, t):
    """One-sided 95 % lower bound on the share of careful yeses among the rows at or above t, as `estimate` gives the
    interval: the careful labels of the labelled rows there (in draw order) and the free labels of every row there,
    in place of the model's answers. PPI++ above its floors; otherwise betting, valid at any number of labels; the
    normal interval stays if betting rejects every share; None without any interval."""
    acc = p >= t
    rows = int(acc.sum())
    here = lab[p[lab] >= t]
    yl, fl = careful[here].astype(float), free[here].astype(float)
    n, k = len(here), int(yl.sum())
    lo, reliable = None, False
    if 0 < k < n:
        rest = acc.copy()
        rest[here] = False
        r = E.ppi_share(free[rest].astype(float), fl, yl, 1 - 2 * ALPHA)
        lo, reliable = r["ci_low"], r["reliable"]
    if not reliable:
        ci = betting.interval(yl, fl, float(free[acc].sum()), rows, alpha=2 * ALPHA)
        if ci is not None:
            lo = ci[0]
    return lo


def pp_threshold(p, careful, free, lab):
    """calibrate's fixed sequence (its candidates and its start at 58 labelled rows), with `pp_lower` as the test."""
    chosen = None
    for t, _ in precision_candidates(p[lab]):
        lo = pp_lower(p, careful, free, lab, t)
        if lo is None or lo < TARGET - 1e-12:
            break
        chosen = t
    return chosen


def count_with(f, y, idx):
    """`estimate`'s interval on the number of yes rows by y, from the labels y[idx] (in draw order), with f in place of
    the model's answers, as `decidesql.pg_count` gives it. Returns (low, high, method)."""
    rows = len(f)
    lab = np.zeros(rows, bool)
    lab[idx] = True
    yl, fl = np.asarray(y)[idx].astype(float), np.asarray(f, float)[idx]
    k = int(yl.sum())
    lo = hi = method = None
    reliable = False
    if 0 < k < len(yl):
        r = E.ppi_share(np.asarray(f, float)[~lab], fl, yl, 1 - ALPHA)
        lo, hi, method, reliable = r["ci_low"] * rows, r["ci_high"] * rows, "normal", r["reliable"]
    if not reliable:
        ci = betting.interval(yl, fl, float(np.sum(f)), rows, alpha=ALPHA)
        if ci is not None:
            lo, hi, method = ci[0] * rows, ci[1] * rows, "betting"
    return lo, hi, method


# ============================================================================== one draw


def draw(pair, direction, pop, rng, counts=False):
    p = pair["p"]
    careful, free = pair[CAREFUL[direction]], pair[FREE[direction]]
    idx = rng.choice(len(p), size=N_LABELS, replace=False)
    fit = lambda labels: calibration.fit(DS.SPEC, [{"noul": float(x)} for x in p[idx]], [bool(v) for v in labels],
                                         TARGET, ALPHA, recall_target=TARGET)
    cals = {"P": fit(careful[idx]), "F": fit(free[idx]),
            "PP200": {"threshold": pp_threshold(p, careful, free, idx)},
            "PP100": {"threshold": pp_threshold(p, careful, free, idx[:HALF])}}
    out = {"t": {a: DS.view(cals[a], pop) for a in ARMS}}
    if counts:
        model = (p >= 0.5).astype(float)
        out["c"] = {"P": count_with(model, careful, idx), "F": count_with(model, free, idx),
                    "PP": count_with(free.astype(float), careful, idx)}
    return out


def run_pair(pair, direction="text", set_name="selection", draws=DRAWS, counts=None):
    DS._fast()
    counts = (set_name == "selection" and direction == "text") if counts is None else counts
    careful = pair[CAREFUL[direction]]
    pop = DS.Population(pair["p"], careful)
    yes = int(careful.sum())
    base = DS._seed({k: pair[k] for k in ("domain", "atom", "decider")} | {"ref": "imperfect"})
    tot = {f"{a}_{k}": 0 for a in ARMS for k in ("acc_claims", "acc_miss", "acc_rows", "dis_claims", "dis_miss", "dis_rows")}
    tot.update({f"count_{a}_{k}": 0 for a in ("P", "F", "PP") for k in ("covered", "none", "width")})
    for i in range(draws):
        out = draw(pair, direction, pop, np.random.default_rng([base, i, STREAM[(direction, set_name)]]), counts)
        for a, (acc, acc_yes, dis, dis_yes) in out["t"].items():
            if acc:
                tot[f"{a}_acc_claims"] += 1
                tot[f"{a}_acc_rows"] += acc
                tot[f"{a}_acc_miss"] += not DS.meets(acc_yes, acc)
            if dis:
                tot[f"{a}_dis_claims"] += 1
                tot[f"{a}_dis_rows"] += dis
                tot[f"{a}_dis_miss"] += bool(yes) and not DS.meets(yes - dis_yes, yes)
        for a, (lo, hi, _) in out.get("c", {}).items():
            if lo is None:
                tot[f"count_{a}_none"] += 1
            else:
                n = len(pair["p"])
                tot[f"count_{a}_covered"] += lo - 1e-9 * n <= yes <= hi + 1e-9 * n
                tot[f"count_{a}_width"] += (hi - lo) / n
    p = pair["p"]
    acc_best, _ = DS.achievable(p, careful)
    row = {k: pair[k] for k in ("domain", "atom", "decider", "family")}
    row.update(direction=direction, set=set_name, rows=len(p), yes=yes, draws=draws, counts=bool(counts),
               agree=float((pair["data"] == pair["text"]).mean()), free_yes=int(pair[FREE[direction]].sum()),
               achievable_accept=acc_best)
    row.update(tot)
    return row


def _job(args):
    return run_pair(*args)


# ============================================================================== the rule and the report


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def _name(r):
    return f"{r['domain']}/{r['atom']}/{r['decider']}"


def precision_test(rows, arm, divisor=PAIRS):
    a = ALPHA / divisor
    key = f"{arm}_acc_miss"
    mean = _mean(r[key] / r["draws"] for r in rows)
    worse = [_name(r) for r in rows if DS.upper_tail(r[key], r["draws"], 0.05) < a]
    return {"mean_miss": mean, "significantly_above": worse, "passes": mean <= 0.05 and not worse}


def accepted(rows, arm):
    return _mean(r[f"{arm}_acc_rows"] / (r["draws"] * r["rows"]) for r in rows)


def rule(by_set):
    out = {}
    for arm in ARMS:
        t = {s: precision_test(r, arm) for s, r in by_set.items()}
        out[arm] = {"tests": t, "passes": all(v["passes"] for v in t.values()),
                    "accepted": accepted([x for r in by_set.values() for x in r], arm)}
    out["F_holds"] = out["F"]["passes"]
    pp, p = out["PP200"], out["P"]
    if pp["passes"] and pp["accepted"] >= 1.1 * p["accepted"]:
        out["decision"] = "build PP200"
    elif pp["passes"]:
        out["decision"] = f"examined, not built: PP200 accepts {pp['accepted'] / p['accepted']:.2f} times what P does"
    else:
        out["decision"] = "examined, not built: PP200 is not valid"
    return out


def table(rows):
    out = {}
    for a in ARMS:
        out[a] = {"precision_miss": _mean(r[f"{a}_acc_miss"] / r["draws"] for r in rows),
                  "recall_miss": _mean(r[f"{a}_dis_miss"] / r["draws"] for r in rows),
                  "certified": _mean(r[f"{a}_acc_claims"] / r["draws"] for r in rows),
                  "accepted": accepted(rows, a),
                  "dismissed": _mean(r[f"{a}_dis_rows"] / (r["draws"] * r["rows"]) for r in rows)}
    counted = [r for r in rows if r["counts"]]
    if counted:
        for a in ("P", "F", "PP"):
            out[f"count_{a}"] = {
                "coverage": _mean(r[f"count_{a}_covered"] / r["draws"] for r in counted),
                "width": _mean(r[f"count_{a}_width"] / max(1, r["draws"] - r[f"count_{a}_none"]) for r in counted)}
    out["achievable"] = _mean(r["achievable_accept"] for r in rows)
    out["agree"] = _mean(r["agree"] for r in rows)
    return out


def _pct(x, d=1):
    return DS._pct(x, d)


def _rows_table(tab):
    lines = ["| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for a in ARMS:
        x = tab[a]
        rec = _pct(x["recall_miss"], 2) if a in ("P", "F") else "–"
        dis = _pct(x["dismissed"]) if a in ("P", "F") else "–"
        lines.append(f"| {a} | {_pct(x['precision_miss'], 2)} | {rec} | {_pct(x['certified'])} | {_pct(x['accepted'], 2)} "
                     f"| {dis} |")
    if "count_P" in tab:
        lines += ["", "| count | coverage of the careful count | width (share of rows) |", "| --- | ---: | ---: |"]
        for a, label in (("P", "careful labels, the model's answers"), ("F", "free labels as careful"),
                         ("PP", "careful labels, the free labels as answers")):
            lines.append(f"| {label} | {_pct(tab[f'count_{a}']['coverage'])} | {_pct(tab[f'count_{a}']['width'], 2)} |")
    lines.append(f"\nAny threshold could accept {_pct(tab['achievable'], 2)} of rows; the two references agree on "
                 f"{_pct(tab['agree'])} of rows.")
    return "\n".join(lines)


def report(verdict, groups, elapsed, draws):
    v = verdict
    lines = ["# Guarantees with imperfect labels (#56)", "",
             f"The 130 pairs of question and model whose rows carry both of DecideSQL's references. {draws} draws per pair "
             f"and set, 200 rows at random; the careful labels are the strict text reference, the free ones the data's "
             f"own. 90 % precision at α = 0.05. No model calls. {elapsed / 60:.1f} minutes.", "", "## The rule", "",
             "| arm | selection: misses (pairs significantly above 5 %) | confirmation | passes | rows accepted |",
             "| --- | --- | --- | --- | ---: |"]
    for a in ARMS:
        t = v[a]["tests"]
        lines.append(f"| {a} | {_pct(t['selection']['mean_miss'], 2)} ({len(t['selection']['significantly_above'])}) | "
                     f"{_pct(t['confirmation']['mean_miss'], 2)} ({len(t['confirmation']['significantly_above'])}) | "
                     f"{'yes' if v[a]['passes'] else 'no'} | {_pct(v[a]['accepted'], 2)} |")
    lines += ["", f"**F's guarantee against the careful labels:** {'holds' if v['F_holds'] else 'does not hold'}.",
              f"**Decision:** {v['decision']}.", ""]
    for name, rows in groups.items():
        lines += [f"## {name}", "", _rows_table(table(rows)), ""]
    return "\n".join(lines)


def run(data=DS.DATA, draws=DRAWS, workers=None, out=OUT):
    t0 = time.time()
    cells, notes = DS.build(data)
    ps = pairs(cells)
    if len(ps) != PAIRS:
        print(f"note: {len(ps)} pairs, not the {PAIRS} the issue counted; the per-pair test keeps 0.05 / {PAIRS}")
    jobs = [(p, "text", s, draws) for s in SETS for p in ps] + [(p, "data", "selection", draws) for p in ps]
    rows = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count(), initializer=DS._fast) as ex:
        for i, row in enumerate(ex.map(_job, jobs, chunksize=1), 1):
            rows.append(row)
            if i % 50 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} pair runs, {(time.time() - t0) / 60:.1f} min", flush=True)
    main = [r for r in rows if r["direction"] == "text"]
    by_set = {s: [r for r in main if r["set"] == s] for s in SETS}
    verdict = rule(by_set)
    groups = {"Both sets": main}
    for d in DS.DOMAINS:
        for atom in sorted({r["atom"] for r in main if r["domain"] == d}):
            groups[f"{d}: {atom}"] = [r for r in main if r["domain"] == d and r["atom"] == atom]
    groups["The other direction (the data's labels careful, the text reference free), selection"] = \
        [r for r in rows if r["direction"] == "data"]
    os.makedirs(out, exist_ok=True)
    cols = list(rows[0])
    with open(f"{out}/cells.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])
    with open(f"{out}/summary.json", "w") as f:
        json.dump({"draws": draws, "labels": N_LABELS, "target": TARGET, "alpha": ALPHA, "pairs": len(ps),
                   "verdict": verdict, "tables": {k: table(v) for k, v in groups.items()}}, f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(report(verdict, groups, time.time() - t0, draws))
    return out
