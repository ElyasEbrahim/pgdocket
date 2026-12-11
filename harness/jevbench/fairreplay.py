"""A fair replay of pgdocket and DecideSQL: a held-out decider, and the same labels for both (#58)

#51 compared the two systems on DecideSQL's 269 cells, each drawing its labels as designed. A fair replay adds two
things. Jev's decisions (`decidejev`), a decider that no choice in pgdocket was made on, form cells built exactly as
#51 built them. And a third arm gives DecideSQL the same 200 random labels that pgdocket drew in that draw.

Arms, 500 draws per cell, no model calls:
- pg: pgdocket as built: 200 labels at random, `calibrate` at 90 % precision and recall, `estimate` with both floors.
- ds: DecideSQL as designed (#51): its stratified 200 labels, its Platt map, rules and count interval.
- ds_same: DecideSQL's map fitted on pg's 200 random labels, unweighted, with the same rules.
pg and ds use #51's seeds, so on the 269 cells they repeat #51's draws.

The rule, fixed in issue #58 before any Jev decision was compared with a label, on Jev's cells, for pg:
- the guarantees hold on held-out data if accept and dismiss misses each average at most 5 %, no Jev cell misses
  significantly more than 5 % (one-sided exact binomial at 0.05 / the Jev cells), count intervals cover at least 94 %
  on average and no Jev cell covers significantly less than 95 %;
- reported in full for every arm, on all 269 cells, the 200 rare and the 69 common ones, and Jev's cells: rows
  accepted and dismissed (as shares and against what any threshold could reach), misses (mean, worst cell, cells
  significantly above 5 %) and count coverage (mean, worst cell).
"""
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pgdocket import calibration

from . import decidejev as J
from . import decidesql as D

OUT = "results/fair-replay"
ARMS = ("pg", "ds", "ds_same")
JEV = "jev-1.14"
KEYS = ("acc_claims", "acc_miss", "acc_rows", "dis_claims", "dis_miss", "dis_rows", "covered", "none")


def jev_cells(data=D.DATA, out=J.OUT):
    """Jev's cells: domain × question × reference, on the rows with both a Jev decision and a label, as `D.build`."""
    root = f"{data}/repo"
    jev = J.load(out)
    cells, notes = [], {}
    for domain in D.DOMAINS:
        refs = {"data": D.data_labels(root, data, domain, notes), "text": D.text_reference(root, domain)}
        for (dom, atom), ps in sorted(jev.items()):
            if dom != domain:
                continue
            for ref in D.REFS:
                lab = refs[ref].get(atom)
                if lab is None:
                    continue
                ids = sorted(i for i in ps if i in lab)
                cells.append({"domain": domain, "atom": atom, "decider": JEV, "family": "held out", "ref": ref,
                              "p": np.array([ps[i] for i in ids], float), "y": np.array([lab[i] for i in ids], int)})
    return cells


def pg_draw(p, y, pop, idx):
    """`D.pg_draw` with the labels' indices given, so that ds_same can use the same ones."""
    cal = calibration.fit(D.SPEC, [{"noul": float(x)} for x in p[idx]], [bool(v) for v in y[idx]], D.TARGET,
                          D.ALPHA, recall_target=D.TARGET)
    acc, acc_yes, dis, dis_yes = D.view(cal, pop)
    lo, hi, method = D.pg_count(p, y, idx)
    return {"acc": acc, "acc_yes": acc_yes, "dis": dis, "dis_yes": dis_yes, "lo": lo, "hi": hi, "method": method}


def ds_same_draw(p, y, idx):
    """DecideSQL's map and rules, fitted on the given labels with equal weights (a random sample needs none)."""
    try:
        a, b = D.ds_platt(p[idx], y[idx])
        q = D.ds_sigmoid(a * D.ds_logit(p) + b)
    except ValueError:
        q = np.asarray(p, float)
    acc, acc_yes = D.expected_precision_set(q, y)
    kept, kept_yes = D.recall_estimate_set(q, y)
    s, v = float(q.sum()), float((q * (1 - q)).sum())
    half = D.Z_DS * math.sqrt(v)
    return {"acc": acc, "acc_yes": acc_yes, "dis": len(p) - kept, "dis_yes": int(np.sum(y)) - kept_yes,
            "lo": s - half, "hi": s + half, "method": "normal"}


def run_cell(cell, draws=D.DRAWS):
    D._fast()
    p, y = cell["p"], cell["y"]
    pop = D.Population(p, y)
    n, yes = pop.n, pop.yes
    base = D._seed(cell)
    tot = {a: dict.fromkeys(KEYS, 0) for a in ARMS}
    for i in range(draws):
        idx = np.random.default_rng([base, i, 0]).choice(n, size=D.N_LABELS, replace=False)   # as D.pg_draw draws
        for a, out in (("pg", pg_draw(p, y, pop, idx)), ("ds", D.ds_draw(p, y, np.random.default_rng([base, i, 1]))),
                       ("ds_same", ds_same_draw(p, y, idx))):
            t = tot[a]
            if out["acc"]:
                t["acc_claims"] += 1
                t["acc_rows"] += out["acc"]
                t["acc_miss"] += not D.meets(out["acc_yes"], out["acc"])
            if out["dis"]:
                t["dis_claims"] += 1
                t["dis_rows"] += out["dis"]
                t["dis_miss"] += bool(yes) and not D.meets(yes - out["dis_yes"], yes)
            if out["lo"] is None:
                t["none"] += 1
            else:
                t["covered"] += out["lo"] - 1e-9 * n <= yes <= out["hi"] + 1e-9 * n
    acc_best, dis_best = D.achievable(p, y)
    row = {k: cell[k] for k in ("domain", "atom", "decider", "family", "ref")}
    row.update(rows=n, yes=yes, draws=draws, achievable_accept=acc_best, achievable_dismiss=dis_best)
    for a, t in tot.items():
        row.update({f"{a}_{k}": v for k, v in t.items()})
    return row


def scope(cells, arm, divisor=None):
    """An arm's figures over a set of cells: utility, misses and count coverage, each with its worst cell."""
    if not cells:
        return None
    a = D.ALPHA / (divisor or len(cells))
    out = {"cells": len(cells)}
    for side, key in (("accept", "acc_miss"), ("dismiss", "dis_miss")):
        r = [c[f"{arm}_{key}"] / c["draws"] for c in cells]
        worst = max(range(len(cells)), key=lambda i: r[i])
        sig = [D._name(c) for c in cells if D.upper_tail(c[f"{arm}_{key}"], c["draws"], D.BARS["miss"]) < a]
        out[f"{side}_miss"] = {"mean": float(np.mean(r)), "worst": r[worst], "worst_cell": D._name(cells[worst]),
                               "significant": sig}
    cov = [c[f"{arm}_covered"] / c["draws"] for c in cells]
    worst = min(range(len(cells)), key=lambda i: cov[i])
    out["coverage"] = {"mean": float(np.mean(cov)), "worst": cov[worst], "worst_cell": D._name(cells[worst]),
                       "significant": [D._name(c) for c in cells
                                       if D.lower_tail(c[f"{arm}_covered"], c["draws"], D.BARS["nominal"]) < a]}
    for side, key, best in (("accept", "acc_rows", "achievable_accept"), ("dismiss", "dis_rows", "achievable_dismiss")):
        share = float(np.mean([c[f"{arm}_{key}"] / (c["draws"] * c["rows"]) for c in cells]))
        reach = float(np.mean([c[best] for c in cells]))
        out[f"{side}_rows"] = {"share": share, "achievable": reach, "of_achievable": share / reach if reach else None}
    out["claims"] = float(np.mean([c[f"{arm}_acc_claims"] / c["draws"] for c in cells]))
    return out


def verdict(jev):
    """The rule fixed in #58, on Jev's cells, for pg."""
    s = scope(jev, "pg")
    holds = {"precision": s["accept_miss"]["mean"] <= D.BARS["miss"] and not s["accept_miss"]["significant"],
             "recall": s["dismiss_miss"]["mean"] <= D.BARS["miss"] and not s["dismiss_miss"]["significant"],
             "counts": s["coverage"]["mean"] >= D.BARS["coverage"] and not s["coverage"]["significant"]}
    return {"holds": holds, "guarantees_hold": all(holds.values()), "figures": s}


def run(data=D.DATA, draws=D.DRAWS, workers=None, out=OUT):
    t0 = time.time()
    old, _ = D.build(data)
    jev = jev_cells(data)
    rows = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count(), initializer=D._fast) as ex:
        for i, row in enumerate(ex.map(run_cell, old + jev, [draws] * (len(old) + len(jev)), chunksize=1), 1):
            rows.append(row)
            if i % 40 == 0:
                print(f"{i}/{len(old) + len(jev)} cells, {(time.time() - t0) / 60:.1f} min", flush=True)
    old_rows = [r for r in rows if r["decider"] != JEV]
    jev_rows = [r for r in rows if r["decider"] == JEV]
    rare = [r for r in old_rows if r["pg_acc_claims"] == 0]                  # #51's 200: pg certified nothing
    common = [r for r in old_rows if r["pg_acc_claims"] > 0]
    scopes = {"269 cells": old_rows, "200 rare": rare, "69 common": common, "Jev, held out": jev_rows,
              "Jev, rare": [r for r in jev_rows if r["pg_acc_claims"] == 0],
              "Jev, common": [r for r in jev_rows if r["pg_acc_claims"] > 0]}
    summary = {"draws": draws, "labels": D.N_LABELS, "target": D.TARGET, "alpha": D.ALPHA, "jev_model": JEV,
               "rare_cells": len(rare), "jev_cells": len(jev_rows),
               "verdict": verdict(jev_rows),
               "scopes": {k: {a: scope(v, a) for a in ARMS} for k, v in scopes.items() if v},
               "jev_by_cell": [{**{k: r[k] for k in ("domain", "atom", "ref", "rows", "yes")},
                                "achievable_accept": r["achievable_accept"],
                                **{f"{a}_{m}": r[f"{a}_{m}"] / r["draws"] for a in ARMS
                                   for m in ("acc_miss", "dis_miss", "covered")},
                                **{f"{a}_accept": r[f"{a}_acc_rows"] / (r["draws"] * r["rows"]) for a in ARMS}}
                               for r in jev_rows],
               "minutes": (time.time() - t0) / 60}
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/summary.json", "w") as f:
        json.dump(summary, f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(render(summary))
    return out


def _p(x):
    return "–" if x is None else f"{100 * x:.1f} %"


NAMES = {"pg": "pgdocket", "ds": "DecideSQL as designed", "ds_same": "DecideSQL, same labels"}


def render(s):
    v = s["verdict"]
    L = ["# A fair replay: a held-out decider, the same labels (#58)", "",
         f"{s['draws']} draws per cell, {s['labels']} labels per draw, targets {_p(s['target'])}; Jev ({s['jev_model']}) "
         f"on DecideSQL's texts and questions as the held-out decider, {s['jev_cells']} cells. "
         f"{s['minutes']:.1f} minutes, no model calls.", "",
         "## The rule (#58): pgdocket's guarantees on Jev's cells", ""]
    f = v["figures"]
    L += [f"- precision: misses {_p(f['accept_miss']['mean'])} on average, worst cell {_p(f['accept_miss']['worst'])}; "
          f"cells significantly above 5 %: {len(f['accept_miss']['significant'])} → **{'holds' if v['holds']['precision'] else 'fails'}**",
          f"- recall: misses {_p(f['dismiss_miss']['mean'])} on average, worst cell {_p(f['dismiss_miss']['worst'])}; "
          f"cells significantly above 5 %: {len(f['dismiss_miss']['significant'])} → **{'holds' if v['holds']['recall'] else 'fails'}**",
          f"- counts: coverage {_p(f['coverage']['mean'])} on average, worst cell {_p(f['coverage']['worst'])}; "
          f"cells significantly below 95 %: {len(f['coverage']['significant'])} → **{'holds' if v['holds']['counts'] else 'fails'}**",
          "", f"**The guarantees {'hold' if v['guarantees_hold'] else 'do not all hold'} on the held-out decider.**", ""]
    L += ["## Every arm, every scope", "",
          "| scope | arm | rows accepted (of achievable) | accept misses: mean · worst cell · cells > 5 % | rows dismissed "
          "(of achievable) | dismiss misses: mean · worst · > 5 % | count coverage: mean · worst · cells < 95 % |",
          "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for name, arms in s["scopes"].items():
        for a, x in arms.items():
            if not x:
                continue
            L.append(f"| {name} ({x['cells']}) | {NAMES[a]} | {_p(x['accept_rows']['share'])} "
                     f"({_p(x['accept_rows']['of_achievable'])}) | {_p(x['accept_miss']['mean'])} · "
                     f"{_p(x['accept_miss']['worst'])} · {len(x['accept_miss']['significant'])} | "
                     f"{_p(x['dismiss_rows']['share'])} ({_p(x['dismiss_rows']['of_achievable'])}) | "
                     f"{_p(x['dismiss_miss']['mean'])} · {_p(x['dismiss_miss']['worst'])} · "
                     f"{len(x['dismiss_miss']['significant'])} | {_p(x['coverage']['mean'])} · "
                     f"{_p(x['coverage']['worst'])} · {len(x['coverage']['significant'])} |")
    L += ["", "## Jev's cells", "",
          "| cell | rows | yes | achievable accept | pgdocket accepts · misses | DecideSQL accepts · misses | same labels "
          "accepts · misses | coverage: pgdocket · DecideSQL |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for c in s["jev_by_cell"]:
        L.append(f"| {c['domain']}/{c['atom']}/{c['ref']} | {c['rows']:,} | {c['yes']:,} | {_p(c['achievable_accept'])} "
                 f"| {_p(c['pg_accept'])} · {_p(c['pg_acc_miss'])} | {_p(c['ds_accept'])} · {_p(c['ds_acc_miss'])} "
                 f"| {_p(c['ds_same_accept'])} · {_p(c['ds_same_acc_miss'])} | {_p(c['pg_covered'])} · {_p(c['ds_covered'])} |")
    return "\n".join(L) + "\n"
