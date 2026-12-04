"""Thresholds for rare answers from labels drawn within the top score band (#53, no API calls)

#51 measured what `calibrate`'s guarantee costs on rare questions. With 200 labels drawn at random, it certified no
threshold in 200 of the 269 cells of DecideSQL's decisions: every question answered yes on 13 % of rows or fewer, where
some threshold could have accepted 3.2 % of rows at 90 % precision. `precision_threshold` starts testing only where at
least 58 labelled rows are accepted, and with 200 labels at random that is the top 30 % of rows.

This draws the labels where the threshold will be: at random within the top band of rows by the model's score.
- Labels drawn at random within the band are a random sample of it.
- So are the labels among them above any threshold inside the band, of the rows above that threshold.
So `precision_threshold`'s guarantee holds unchanged for thresholds inside the band.

The band is set from the model's scores alone, before any label:
- the top K rows by P(yes), with K = max(n, c × the rows the model answers yes);
- every row tied with the K-th included;
- at most every row.

When the band holds n rows or fewer, every row of it is labelled.

The rule, fixed in issue #53 before any band was drawn:
1. An arm is valid if, on #51's draws and on fresh ones, its misses average at most 5.0 % over the cells and no cell
   misses significantly more than 5 % (one-sided exact binomial test at 0.05 / 269).
2. Value is the mean share of rows an arm accepts on the 200 cells where 200 labels at random certified nothing in #51,
   against the 3.2 % some threshold could accept there.
3. The valid band arm that accepts the most there is built, if it reaches at least half of that; otherwise examined, not
   built.
"""
import csv
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pgdocket import metrics as M

from . import decidesql as DS

OUT = "results/score-band"
N_LABELS = 200
DRAWS = 500
TARGET, ALPHA = 0.90, 0.05
ARMS = ("U", "B1", "B2", "B4")
MULT = {"B1": 1, "B2": 2, "B4": 4}
SETS = ("selection", "confirmation")
# the seed streams: #51's labels at random were draw i of default_rng([cell seed, i, 0]); #52's fresh ones [.., 3]
TAIL = {("U", "selection"): 0, ("U", "confirmation"): 3,
        **{(a, "selection"): 10 + MULT[a] for a in MULT}, **{(a, "confirmation"): 20 + MULT[a] for a in MULT}}


def band(p, c, n=N_LABELS):
    """The band for multiplier c: indices of the top K rows by P(yes), K = max(n, c × the rows the model answers yes),
    with every row tied with the K-th, at most every row. From the scores alone."""
    p = np.asarray(p, float)
    k = min(len(p), max(n, math.ceil(c * int((p >= 0.5).sum()))))
    cut = np.sort(p)[::-1][k - 1]
    return np.flatnonzero(p >= cut), float(cut)


def labels(arm, p, rows, rng, n=N_LABELS):
    """The rows an arm labels: n at random from all rows (U) or from its band, or the whole band when it is small."""
    if arm == "U":
        return rng.choice(len(p), size=n, replace=False)
    return rows if len(rows) <= n else rng.choice(rows, size=n, replace=False)


def threshold(p, y, idx):
    """`precision_threshold` on the labelled rows, as `calibrate` runs it for a yes/no decision: the lowest certified
    threshold on P(yes) (None if none), and why there is none: no candidate with 58 labelled rows accepted ("too few"),
    or the first test failing ("short")."""
    th = M.precision_threshold(p[idx], y[idx].astype(float), TARGET, ALPHA)
    if th["chosen"]:
        return th["chosen"]["threshold"], None
    return None, ("short" if th["tested"] else "too few")


def run_cell(cell, draws=DRAWS):
    """A cell's draws for every arm and set: thresholds certified, misses, rows accepted, and why none was."""
    DS._fast()
    p, y = cell["p"], cell["y"]
    pop = DS.Population(p, y)
    base = DS._seed(cell)
    bands = {a: band(p, MULT[a]) for a in MULT}
    out = {"name": DS._name(cell), "domain": cell["domain"], "family": cell["family"], "ref": cell["ref"],
           "rows": pop.n, "yes": pop.yes, "draws": draws, "model_yes": int((p >= 0.5).sum()),
           "achievable": DS.achievable(p, y)[0], "band_rows": {a: len(bands[a][0]) for a in MULT}}
    for arm in ARMS:
        rows = bands[arm][0] if arm in MULT else None
        for s in SETS:
            t = {"claims": 0, "miss": 0, "acc_rows": 0, "too_few": 0, "short": 0}
            for i in range(draws):
                idx = labels(arm, p, rows, np.random.default_rng([base, i, TAIL[(arm, s)]]))
                thr, why = threshold(p, y, idx)
                if thr is None:
                    t["too_few" if why == "too few" else "short"] += 1
                    continue
                below, below_yes = pop.below(thr)
                acc, acc_yes = pop.n - below, pop.yes - below_yes
                t["claims"] += 1
                t["acc_rows"] += acc
                t["miss"] += not DS.meets(acc_yes, acc)
            out[f"{arm}_{s}"] = t
    return out


def never_certified(path="results/decidesql/cells.csv"):
    """The cells where 200 labels at random certified no threshold in any of #51's draws."""
    return {f"{r['domain']}/{r['atom']}/{r['decider']}/{r['ref']}" for r in csv.DictReader(open(path))
            if int(r["pg_acc_claims"]) == 0}


def check_reproduction(rows, path="results/decidesql/cells.csv"):
    """U on #51's draws must give #51's thresholds: the same claims, misses and rows accepted in every cell."""
    stored = {f"{r['domain']}/{r['atom']}/{r['decider']}/{r['ref']}": (int(r["pg_acc_claims"]), int(r["pg_acc_miss"]),
                                                                       int(r["pg_acc_rows"]))
              for r in csv.DictReader(open(path))}
    differ = [r["name"] for r in rows
              if stored.get(r["name"]) != tuple(r["U_selection"][k] for k in ("claims", "miss", "acc_rows"))]
    return {"cells": len(rows), "differ": differ}


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def rule(rows, never):
    """The rule fixed in issue #53."""
    a = ALPHA / len(rows)
    out = {"per_cell_level": a, "arms": {}}
    rare = [r for r in rows if r["name"] in never]
    achievable = _mean(r["achievable"] for r in rare)
    for arm in ARMS:
        v = {}
        for s in SETS:
            miss = [r[f"{arm}_{s}"]["miss"] / r["draws"] for r in rows]
            worse = [r["name"] for r in rows if DS.upper_tail(r[f"{arm}_{s}"]["miss"], r["draws"], 0.05) < a]
            v[s] = {"mean_miss": _mean(miss), "worst": max(miss), "significantly_above": worse,
                    "valid": _mean(miss) <= 0.05 and not worse}
        accept = _mean(r[f"{arm}_selection"]["acc_rows"] / (r["draws"] * r["rows"]) for r in rare)
        v["valid"] = all(v[s]["valid"] for s in SETS)
        v["rare_accept"], v["rare_share_of_achievable"] = accept, accept / achievable
        v["rare_claims"] = _mean(r[f"{arm}_selection"]["claims"] / r["draws"] for r in rare)
        out["arms"][arm] = v
    out["rare_cells"], out["rare_achievable"] = len(rare), achievable
    ok = [arm for arm in MULT if out["arms"][arm]["valid"] and out["arms"][arm]["rare_accept"] >= achievable / 2]
    out["chosen"] = max(ok, key=lambda arm: out["arms"][arm]["rare_accept"]) if ok else None
    return out


def _pct(x, d=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f} %"


def breakdown(rows, never):
    """Per arm, on the rare cells by domain and on the other cells: claims, rows accepted, misses, and why a draw
    certified nothing."""
    parts = {"rare: " + d: [r for r in rows if r["name"] in never and r["domain"] == d] for d in DS.DOMAINS}
    parts["the other cells"] = [r for r in rows if r["name"] not in never]
    out = {}
    for name, part in parts.items():
        if not part:
            continue
        out[name] = {"cells": len(part), "achievable": _mean(r["achievable"] for r in part)}
        for arm in ARMS:
            t = [r[f"{arm}_selection"] for r in part]
            out[name][arm] = {
                "claims": _mean(x["claims"] / r["draws"] for x, r in zip(t, part)),
                "accept": _mean(x["acc_rows"] / (r["draws"] * r["rows"]) for x, r in zip(t, part)),
                "miss": _mean(x["miss"] / r["draws"] for x, r in zip(t, part)),
                "too_few": _mean(x["too_few"] / r["draws"] for x, r in zip(t, part)),
                "short": _mean(x["short"] / r["draws"] for x, r in zip(t, part))}
    return out


def report(rows, verdict, parts, repro, elapsed):
    L = ["# Thresholds for rare answers from labels drawn within the top score band (#53)", "",
         f"DecideSQL's {len(rows)} cells, {rows[0]['draws']} draws per arm and set, {N_LABELS} labels per draw, "
         f"90 % precision at α = 0.05. No API calls. {elapsed / 60:.1f} minutes.", "",
         f"**Checked first.** Labels at random on #51's draws give #51's thresholds in "
         f"{repro['cells'] - len(repro['differ'])} of {repro['cells']} cells.", "",
         "## The rule (issue #53)", "",
         f"Value is on the {verdict['rare_cells']} cells where labels at random certified nothing in #51; there some "
         f"threshold could accept {_pct(verdict['rare_achievable'], 2)} of rows on average, and the bar is half of that.",
         "", "| arm | misses, #51's draws (worst cell) | fresh draws (worst cell) | cells significantly above 5 % | valid "
         "| rare cells: draws certified | rows accepted | of achievable |", "|---|---|---|---|---|---|---|---|"]
    for arm in ARMS:
        v = verdict["arms"][arm]
        sig = len(v["selection"]["significantly_above"]) + len(v["confirmation"]["significantly_above"])
        L.append(f"| {arm} | {_pct(v['selection']['mean_miss'], 2)} ({_pct(v['selection']['worst'])}) | "
                 f"{_pct(v['confirmation']['mean_miss'], 2)} ({_pct(v['confirmation']['worst'])}) | {sig} | "
                 f"{'yes' if v['valid'] else 'no'} | {_pct(v['rare_claims'])} | {_pct(v['rare_accept'], 2)} | "
                 f"{_pct(v['rare_share_of_achievable'], 0)} |")
    c = verdict["chosen"]
    L += ["", f"**Outcome:** {c + ' is built' if c else 'no band arm passes: examined, not built'}.", "",
          "## By domain (#51's draws)", "",
          "| cells | arm | draws certified | rows accepted | achievable | misses | none: too few rows | none: precision short |",
          "|---|---|---|---|---|---|---|---|"]
    for name, part in parts.items():
        for arm in ARMS:
            x = part[arm]
            L.append(f"| {name} ({part['cells']}) | {arm} | {_pct(x['claims'])} | {_pct(x['accept'], 2)} | "
                     f"{_pct(part['achievable'], 2)} | {_pct(x['miss'], 2)} | {_pct(x['too_few'])} | {_pct(x['short'])} |")
    return "\n".join(L) + "\n"


def run(data=DS.DATA, draws=DRAWS, workers=None, out=OUT):
    t0 = time.time()
    cells, _ = DS.build(data)
    rows = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as ex:
        for i, r in enumerate(ex.map(run_cell, cells, [draws] * len(cells), chunksize=1), 1):
            rows.append(r)
            if i % 50 == 0 or i == len(cells):
                print(f"{i}/{len(cells)} cells, {(time.time() - t0) / 60:.1f} min", flush=True)
    never = never_certified()
    verdict, parts, repro = rule(rows, never), breakdown(rows, never), check_reproduction(rows)
    os.makedirs(out, exist_ok=True)
    import json
    with open(f"{out}/results.json", "w") as f:
        json.dump({"draws": draws, "labels": N_LABELS, "verdict": verdict, "breakdown": parts, "reproduction": repro,
                   "cells": rows}, f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(report(rows, verdict, parts, repro, time.time() - t0))
    return out
