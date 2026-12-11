"""Free labels from the review queue: thresholds from review and audit labels (#55, no API calls)

A decision in use produces two kinds of label that `calibrate` leaves out: review labels (people review the rows
between the recall threshold and the precision threshold) and audit labels (`pgdocket audit` labels a random draw of
the rows `auto` decided, #23). Together they are a stratified sample with known probabilities: every row of the
review band, and a uniform random share of the rows the threshold accepts.

The bound (arm S): for a candidate t′, the rows at or above it are two parts, the review band's rows at or above t′
(every one labelled) and the rows the current threshold accepts (audited at random). The lower bound on precision is
the parts' Clopper–Pearson bounds at α/2 each, weighted by each part's share of the table's rows at or above t′; a part
with no rows gives the other all of α. Candidates are the table's score quantiles accepting 1 %, 2 %, ... of its rows,
tested in calibrate's fixed sequence from the fewest rows accepted down, stopping at the first failure, starting once
at least 58 labelled rows are at or above the candidate. Rows labelled before the band was set are left out.

One draw, on DecideSQL's cells (#51):
1. The cell's rows are split at random: the table now (half) and the rows to come (half).
2. Stage 1, as today: 200 labels at random from the table; `calibration.fit` at 90 % precision and recall, α = 0.05,
   gives t₁ and r₁.
3. Operations: every other row of the table in the review band [r₁, t₁) is labelled (with no precision threshold the
   band runs to the top; with no recall threshold, from the bottom). Each other row of the table at or above t₁ is
   audited with probability q = 100 / those rows, at most 1.
4. Arms, for the precision threshold: P, t₁ unchanged; R, `calibration.fit` on the 200 labels plus as many more at
   random from the table as S's audit drew; S, the bound above.
A miss: the whole cell's rows (the table and the rows to come) at or above the threshold are below 90 % precision.

The rule, fixed in issue #55 before any arm was run:
1. Valid: on both sets (selection, confirmation), misses average at most 5.0 % over the cells and no cell misses
   significantly more than 5 % (one-sided exact binomial test at 0.05 / 269).
2. Value: the share of the cell's rows an arm accepts, averaged over the cells and both sets.
3. S is built if it is valid and accepts at least a tenth more than R; otherwise examined, not built.
"""
import csv
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pgdocket import calibration
from pgdocket import metrics as M

from . import decidesql as DS
from .clusters import _betainc_scalar

OUT = "results/review-queue"
N_LABELS = 200
AUDIT = 100                  # expected audit labels: q = AUDIT / the rows the threshold accepts
DRAWS = 500
TARGET, ALPHA = 0.90, 0.05
CELLS = 269
STEPS = 100                  # S's candidates accept 1 %, 2 %, ... of the table's rows
MIN_LABELLED = 58            # calibrate's start: twice the 29 rows a 90 % target needs at α = 0.05
ARMS = ("P", "R", "S")
SCOPES = ("cell", "table", "coming")
SETS = ("selection", "confirmation")
STREAM = {"selection": 90, "confirmation": 95}


# ============================================================================== the bound


def cp_lower(k, n, a):
    """Clopper–Pearson's one-sided lower bound, memoised as calibrate computes it."""
    return M.clopper_pearson_lower(int(k), int(n), a) if n else 0.0


def cp_at_least(k, n, a, x):
    """True when Clopper–Pearson's lower bound from k of n at level a is at least x: P(Beta(k, n − k + 1) ≤ x) ≤ a.
    One incomplete beta, so a part of thousands of labelled rows costs no more than one of fifty."""
    if x <= 0:
        return True
    if x >= 1 or k <= 0 or n <= 0:
        return False
    return _betainc_scalar(float(k), float(n - k + 1), float(x)) <= a


def s_threshold(p, y, rows, band, audit, t1, lo=-math.inf):
    """S's threshold, or None.
    rows: the table's rows not labelled in stage 1 (a mask); band: those in the review band, every one labelled;
    audit: those at or above t₁ that were audited; t₁ the stage-1 threshold (None: no rows accepted); lo the band's
    lower edge, r₁. Below it a candidate would also accept rows answered no automatically, which nobody labelled:
    the two parts no longer cover the rows at or above it, so the sequence stops there."""
    ps = np.sort(p[rows])
    n = len(ps)
    if not n:
        return None
    acc = rows & (p >= t1) if t1 is not None else np.zeros(len(p), bool)
    bp = np.sort(p[band])
    order = np.argsort(p[band], kind="stable")
    by = np.concatenate([[0], np.cumsum(y[band][order][::-1])])          # yes rows among the top j band rows
    ap, ay = p[audit], y[audit]
    a_total, a_yes, acc_rows = int(audit.sum()), int(ay.sum()), int(acc.sum())
    la_all = None                       # the audit part's bound at α/2 below t₁, where the part is all of it
    chosen, last = None, None
    for i in range(1, STEPS + 1):
        t = float(np.quantile(ps, 1 - i / STEPS))
        if last is not None and t == last:
            continue
        if t < lo:
            break
        nb = len(bp) - int(np.searchsorted(bp, t, "left"))           # band rows at or above t, all labelled
        kb = int(by[nb])
        if t1 is not None and t >= t1:                                # above t₁: only the accepted part
            above = ap >= t
            ma, ka = int(above.sum()), int(ay[above].sum())
            na = int((p[acc] >= t).sum())
        else:
            ma, ka, na = a_total, a_yes, acc_rows
        if nb + ma < MIN_LABELLED:
            continue
        last = t
        if na and nb:                                                 # both parts: t is below t₁
            if la_all is None:
                la_all = cp_lower(a_yes, a_total, ALPHA / 2)
            wb = nb / (nb + na)
            need = (TARGET - (1 - wb) * la_all) / wb                  # what the band's bound must reach
            ok = cp_at_least(kb, nb, ALPHA / 2, need)
        elif nb:
            ok = cp_at_least(kb, nb, ALPHA, TARGET)
        else:
            ok = cp_at_least(ka, ma, ALPHA, TARGET)
        if not ok:
            break
        chosen = t
    return chosen


# ============================================================================== one draw


def _accepted(pop, t):
    if t is None:
        return 0, 0
    b, by = pop.below(t)
    return pop.n - b, pop.yes - by


def draw(p, y, cell_pop, rng):
    n = len(p)
    table = np.zeros(n, bool)
    table[rng.permutation(n)[: n // 2]] = True
    t_idx = np.flatnonzero(table)
    s1 = rng.choice(t_idx, size=N_LABELS, replace=False)
    cal = calibration.fit(DS.SPEC, [{"noul": float(x)} for x in p[s1]], [bool(v) for v in y[s1]], TARGET, ALPHA,
                          recall_target=TARGET)
    t1, r1 = cal.get("threshold"), cal.get("recall_threshold")
    rows = table.copy()
    rows[s1] = False
    lo = -math.inf if r1 is None else r1
    hi = math.inf if t1 is None else t1
    band = rows & (p >= lo) & (p < hi)
    acc = rows & (p >= hi)
    q = min(1.0, AUDIT / acc.sum()) if acc.any() else 0.0
    audit = acc & (rng.random(n) < q)
    m = int(audit.sum())
    extra = rng.choice(np.flatnonzero(rows), size=min(m, int(rows.sum())), replace=False)
    r_idx = np.concatenate([s1, extra])
    cal_r = calibration.fit(DS.SPEC, [{"noul": float(x)} for x in p[r_idx]], [bool(v) for v in y[r_idx]], TARGET,
                            ALPHA, recall_target=TARGET)
    th = {"P": t1, "R": cal_r.get("threshold"), "S": s_threshold(p, y, rows, band, audit, t1, lo)}
    pops = {"cell": cell_pop, "table": DS.Population(p[table], y[table]),
            "coming": DS.Population(p[~table], y[~table])}
    out = {(a, sc): _accepted(pops[sc], th[a]) + (pops[sc].n,) for a in ARMS for sc in SCOPES}
    labels = {"random": N_LABELS, "extra": m, "review": int(band.sum()), "certified_stage1": t1 is not None}
    return out, labels


def run_cell(cell, set_name="selection", draws=DRAWS):
    DS._fast()
    p, y = cell["p"], cell["y"]
    pop, base = DS.Population(p, y), DS._seed(cell)
    tot = {f"{a}_{sc}_{k}": 0 for a in ARMS for sc in SCOPES for k in ("claims", "miss", "rows", "size")}
    tot.update(extra=0, review=0, certified_stage1=0)
    for i in range(draws):
        out, lab = draw(p, y, pop, np.random.default_rng([base, i, STREAM[set_name]]))
        for (a, sc), (acc, acc_yes, size) in out.items():
            k = f"{a}_{sc}_"
            tot[k + "size"] += size
            if acc:
                tot[k + "claims"] += 1
                tot[k + "rows"] += acc
                tot[k + "miss"] += not DS.meets(acc_yes, acc)
        tot["extra"] += lab["extra"]
        tot["review"] += lab["review"]
        tot["certified_stage1"] += lab["certified_stage1"]
    row = {k: cell[k] for k in ("domain", "atom", "decider", "family", "ref")}
    acc_best, _ = DS.achievable(p, y)
    row.update(set=set_name, rows=len(p), yes=int(y.sum()), draws=draws, achievable_accept=acc_best)
    row.update(tot)
    return row


def _job(args):
    return run_cell(*args)


# ============================================================================== the rule and the report


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def accepted(rows, arm, scope="cell"):
    return _mean(r[f"{arm}_{scope}_rows"] / r[f"{arm}_{scope}_size"] for r in rows)


def tests(rows, arm, scope="cell", divisor=CELLS):
    a = ALPHA / divisor
    key = f"{arm}_{scope}_miss"
    mean = _mean(r[key] / r["draws"] for r in rows)
    worse = [DS._name(r) for r in rows if DS.upper_tail(r[key], r["draws"], 0.05) < a]
    return {"mean_miss": mean, "significantly_above": worse, "passes": mean <= 0.05 and not worse}


def rule(by_set):
    out = {}
    all_rows = [x for r in by_set.values() for x in r]
    for arm in ARMS:
        t = {s: tests(r, arm) for s, r in by_set.items()}
        out[arm] = {"tests": t, "valid": all(v["passes"] for v in t.values()), "accepted": accepted(all_rows, arm)}
    s, r = out["S"], out["R"]
    if s["valid"] and s["accepted"] >= 1.1 * r["accepted"]:
        out["decision"] = "build S"
    elif s["valid"]:
        out["decision"] = f"examined, not built: S accepts {s['accepted'] / r['accepted']:.2f} times what R does"
    else:
        out["decision"] = "examined, not built: S is not valid"
    return out


def rare_cells(path="results/decidesql/cells.csv"):
    """The cells where 200 labels at random certified no threshold in #51."""
    with open(path) as f:
        return {f"{r['domain']}/{r['atom']}/{r['decider']}/{r['ref']}" for r in csv.DictReader(f)
                if int(r["pg_acc_claims"]) == 0}


def table_for(rows):
    out = {}
    for a in ARMS:
        for sc in SCOPES:
            out[f"{a}/{sc}"] = {"miss": _mean(r[f"{a}_{sc}_miss"] / r["draws"] for r in rows),
                                "claims": _mean(r[f"{a}_{sc}_claims"] / r["draws"] for r in rows),
                                "accepted": accepted(rows, a, sc)}
    out["labels"] = {"extra": _mean(r["extra"] / r["draws"] for r in rows),
                     "review": _mean(r["review"] / r["draws"] for r in rows),
                     "stage1_certified": _mean(r["certified_stage1"] / r["draws"] for r in rows)}
    out["achievable"] = _mean(r["achievable_accept"] for r in rows)
    return out


def _pct(x, d=1):
    return DS._pct(x, d)


def report(verdict, tables, elapsed, draws):
    v = verdict
    lines = ["# Free labels from the review queue (#55)", "",
             f"DecideSQL's cells, {draws} draws per cell and set: the table is a random half of the cell, 200 labels "
             f"at random from it, then the review band labelled and about {AUDIT} audit labels. 90 % precision at "
             f"α = 0.05. No model calls. {elapsed / 60:.1f} minutes.", "", "## The rule", "",
             "| arm | selection: misses (cells significantly above 5 %) | confirmation | valid | rows accepted |",
             "| --- | --- | --- | --- | ---: |"]
    for a in ARMS:
        t = v[a]["tests"]
        lines.append(f"| {a} | {_pct(t['selection']['mean_miss'], 2)} ({len(t['selection']['significantly_above'])}) | "
                     f"{_pct(t['confirmation']['mean_miss'], 2)} ({len(t['confirmation']['significantly_above'])}) | "
                     f"{'yes' if v[a]['valid'] else 'no'} | {_pct(v[a]['accepted'], 2)} |")
    lines += ["", f"**Decision:** {v['decision']}.", ""]
    for name, tab in tables.items():
        lines += [f"## {name}", "", "| arm / scope | misses | draws certified | rows accepted |",
                  "| --- | ---: | ---: | ---: |"]
        for k, x in tab.items():
            if "/" in k:
                lines.append(f"| {k} | {_pct(x['miss'], 2)} | {_pct(x['claims'])} | {_pct(x['accepted'], 2)} |")
        lab = tab["labels"]
        lines += ["", f"Labels per draw: 200 at random; extra (audit for S, at random for R) {lab['extra']:.1f}; "
                      f"reviewed in the band (free) {lab['review']:.0f}. Stage 1 certified a threshold in "
                      f"{_pct(lab['stage1_certified'])} of draws. Any threshold could accept "
                      f"{_pct(tab['achievable'], 2)} of rows.", ""]
    return "\n".join(lines)


def run(data=DS.DATA, draws=DRAWS, workers=None, out=OUT):
    t0 = time.time()
    cells, notes = DS.build(data)
    rare = rare_cells()
    jobs = [(c, s, draws) for s in SETS for c in cells]
    rows = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count(), initializer=DS._fast) as ex:
        for i, row in enumerate(ex.map(_job, jobs, chunksize=1), 1):
            rows.append(row)
            if i % 50 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} cell runs, {(time.time() - t0) / 60:.1f} min", flush=True)
    by_set = {s: [r for r in rows if r["set"] == s] for s in SETS}
    verdict = rule(by_set)
    tables = {"All cells, both sets": table_for(rows),
              "The 200 cells where 200 labels at random certified nothing in #51":
                  table_for([r for r in rows if DS._name(r) in rare]),
              "The other 69 cells": table_for([r for r in rows if DS._name(r) not in rare])}
    by_domain = {d: table_for([r for r in rows if r["domain"] == d]) for d in DS.DOMAINS}
    os.makedirs(out, exist_ok=True)
    cols = list(rows[0])
    with open(f"{out}/cells.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])
    with open(f"{out}/summary.json", "w") as f:
        json.dump({"draws": draws, "labels": N_LABELS, "audit": AUDIT, "target": TARGET, "alpha": ALPHA,
                   "verdict": verdict, "tables": tables, "by_domain": by_domain, "rare_cells": len(rare)},
                  f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(report(verdict, {**tables, **{f"Domain: {d}": t for d, t in by_domain.items()}},
                       time.time() - t0, draws))
    return out
