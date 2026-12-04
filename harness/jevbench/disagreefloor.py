"""A floor on disagreements for `estimate`'s usual interval (#52, no API calls)

#51 found a limit in `estimate`'s usual interval (PPI++, estimate ± z·se). pgdocket trusts it once the labels hold 10
rows with the answer and 10 without. In one cell of DecideSQL's decisions it held in only 91.0 % of draws: the model's
errors were rare and nearly all false yeses, so 200 labels held few disagreements. The correction is made of those
rows, so with few of them its error bar is too short.

This compares a second floor: the usual interval also needs at least D labelled rows where the model's answer and the
label disagree. Below either floor, the betting interval is used, as `docket.estimate()` already does below the first.
Candidates D = 5, 10, 15, 20, 30; before #52, D = 0.

The rule, fixed in issue #52 before any interval was computed with such a floor:
- D is valid if, on each of three sets:
  - no cell's intervals hold the true count significantly less than 95 % of the time (one-sided exact binomial test at
    0.05 over the set's cells);
  - on the two DecideSQL sets, coverage averages at least 94 %.
- The smallest valid D is built. If none is valid, the floor is examined, not built.

The three sets:
1. selection: DecideSQL's 269 cells on #51's own draws (500 per cell, the same 200 labels);
2. confirmation: the same cells, 500 fresh draws;
3. pgdocket's own data as #30 measured it: Kubernetes issues and CFPB complaints, Jev and Laya, every answer, 50 to
   300 labels, 2,000 draws each (152 cells).

Reported either way: coverage per cell, draws moved to betting, and half-widths against D = 0's. #30's rounds of
`estimate --by` are run with D = 0 and with the chosen floor.

Each draw's usual interval, betting interval and disagreements are computed once, and every floor is applied to the
same draws, so the floors are compared paired. DecideSQL's downloaded data is read under `python -I`, as in #51.
"""
import hashlib
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pgdocket import betting
from pgdocket import estimate as E

OUT = "results/disagree-floor"
CANDIDATES = (0, 5, 10, 15, 20, 30)
LEVEL = 0.95
N_LABELS = 200
DRAWS = {"selection": 500, "confirmation": 500, "own": 2000}
OWN_SIZES = (50, 100, 200, 300)
SETS = ("selection", "confirmation", "own")
TITLE = {"selection": "DecideSQL, #51's draws", "confirmation": "DecideSQL, fresh draws",
         "own": "pgdocket's own data (Kubernetes, CFPB)"}


def one_draw(y, f, idx):
    """What `docket.estimate()` uses from one draw of labels (`idx`, in the order drawn).

    Returns:
    - whether the labels hold MIN_EACH_SIDE rows each way;
    - the labelled disagreements;
    - the usual interval, as counts (None when every label is the same);
    - the betting interval, as counts (None when it rejects every share)."""
    n_rows = len(y)
    yl, fl = y[idx], f[idx]
    n, k = len(idx), int(yl.sum())
    normal = None
    if 0 < k < n:
        labelled = np.zeros(n_rows, bool)
        labelled[idx] = True
        r = E.ppi_share(f[~labelled], fl, yl, LEVEL)
        normal = (r["ci_low"] * n_rows, r["ci_high"] * n_rows)
    ci = betting.interval(yl, fl, float(f.sum()), n_rows, alpha=1 - LEVEL)
    return min(k, n - k) >= E.MIN_EACH_SIDE, E.disagreements(fl, yl), normal, (
        None if ci is None else (ci[0] * n_rows, ci[1] * n_rows))


def reported(floor, each, d, normal, bet):
    """The interval `docket.estimate()` gives with a disagreement floor:
    - the usual one when both floors hold;
    - betting otherwise;
    - when betting rejects every share, the usual one if there is one (flagged), else none."""
    if normal is not None and each and d >= floor:
        return normal, "normal"
    if bet is not None:
        return bet, "betting"
    return normal, ("flagged" if normal is not None else "none")


def run_cell(task):
    """A cell's draws under every floor: intervals that hold the count, by method, and their summed half-widths."""
    y, f, seeds, n_labels, draws = task["y"], task["f"], task["seeds"], task["n"], task["draws"]
    truth, n_rows = float(y.sum()), len(y)
    out = {D: {"covered": 0, "betting": 0, "flagged": 0, "none": 0, "half": 0.0, "with": 0} for D in CANDIDATES}
    disagree = []
    for i in range(draws):
        key = [*seeds, i] if task.get("tail") is None else [*seeds, i, task["tail"]]
        idx = np.random.default_rng(key).choice(n_rows, size=n_labels, replace=False)
        each, d, normal, bet = one_draw(y, f, idx)
        disagree.append(d)
        for D in CANDIDATES:
            ci, method = reported(D, each, d, normal, bet)
            t = out[D]
            if method != "normal":
                t[method] += 1
            if ci is None:
                continue
            t["with"] += 1
            t["covered"] += ci[0] - 1e-9 * n_rows <= truth <= ci[1] + 1e-9 * n_rows
            t["half"] += (ci[1] - ci[0]) / 2
    return {"name": task["name"], "set": task["set"], "rows": n_rows, "yes": truth / n_rows, "labels": n_labels,
            "draws": draws, "disagree_median": float(np.median(disagree)), "floors": out}


def _seed(name):
    return int(hashlib.sha256(name.encode()).hexdigest()[:12], 16)


def decidesql_tasks(data):
    """Sets 1 and 2: DecideSQL's cells. #51's pgdocket draw `i` of a cell was default_rng([seed, i, 0]); fresh draws
    are default_rng([seed, i, 3])."""
    from . import decidesql as DS
    cells, _ = DS.build(data)
    tasks = []
    for c in cells:
        f = (c["p"] >= 0.5).astype(float)
        name = DS._name(c)
        for s, tail in (("selection", 0), ("confirmation", 3)):
            tasks.append({"name": name, "set": s, "y": c["y"].astype(float), "f": f, "seeds": [DS._seed(c)],
                          "tail": tail, "n": N_LABELS, "draws": DRAWS[s]})
    return tasks


def own_tasks():
    """Set 3: #30's data. Every answer of Kubernetes SIG routing and CFPB product, Jev and Laya, at 50–300 labels."""
    from . import bettingvalidate as BV
    sets, _ = BV.datasets()
    tasks = []
    for dataset, models in sets.items():
        for model, answers in models.items():
            for a, (y, f) in answers.items():
                for n in OWN_SIZES:
                    name = f"{dataset} / {model} / {a} / {n} labels"
                    tasks.append({"name": name, "set": "own", "y": y.astype(float), "f": f.astype(float),
                                  "seeds": [_seed(name)], "tail": None, "n": n, "draws": DRAWS["own"]})
    return tasks


def lower_tail(k, n, p):
    """P(X ≤ k) for X ~ Binomial(n, p), exactly, in log space: P(n − X ≥ n − k) with n − X ~ Binomial(n, 1 − p)."""
    from pgdocket.metrics import _log_binom_tail
    return math.exp(_log_binom_tail(n - k, n, 1 - p))


def rule(cells):
    """The rule fixed in issue #52: per floor and set, the cells significantly below 95 % and the mean coverage."""
    out = {"floors": {}}
    for D in CANDIDATES:
        per = {}
        for s in SETS:
            part = [c for c in cells if c["set"] == s]
            a = 0.05 / len(part)
            cov = [c["floors"][D]["covered"] / c["draws"] for c in part]
            below = [c["name"] for c in part if lower_tail(c["floors"][D]["covered"], c["draws"], LEVEL) < a]
            mean = sum(cov) / len(cov)
            per[s] = {"cells": len(part), "per_cell_level": a, "mean_coverage": mean, "lowest": min(cov),
                      "significantly_below": below,
                      "valid": not below and (s == "own" or mean >= 0.94)}
        out["floors"][D] = {"sets": per, "valid": all(v["valid"] for v in per.values())}
    valid = [D for D in CANDIDATES if D > 0 and out["floors"][D]["valid"]]
    out["chosen"] = min(valid) if valid else None
    return out


def cost(cells):
    """Per floor and set: the share of draws on betting, and the mean half-width as a share of D = 0's (mean over the
    set's cells of the cell's mean half-width under D, divided by the same under D = 0)."""
    out = {}
    for D in CANDIDATES:
        out[D] = {}
        for s in SETS:
            part = [c for c in cells if c["set"] == s]
            bet = sum(c["floors"][D]["betting"] for c in part) / sum(c["draws"] for c in part)
            ratios = [(c["floors"][D]["half"] / max(1, c["floors"][D]["with"]))
                      / (c["floors"][0]["half"] / max(1, c["floors"][0]["with"]))
                      for c in part if c["floors"][0]["half"] > 0]
            out[D][s] = {"betting_share": bet, "half_width_vs_today": sum(ratios) / len(ratios),
                         "worst_half_width_vs_today": max(ratios)}
    return out


def check_reproduction(cells):
    """With D = 0, set 1 must give #51's pgdocket coverage in every cell (results/decidesql/cells.csv): the same draws,
    and the interval `docket.estimate()` gave."""
    import csv
    stored = {f"{r['domain']}/{r['atom']}/{r['decider']}/{r['ref']}": int(r["pg_covered"])
              for r in csv.DictReader(open("results/decidesql/cells.csv"))}
    sel = [c for c in cells if c["set"] == "selection"]
    differ = [c["name"] for c in sel if stored.get(c["name"]) != c["floors"][0]["covered"]]
    return {"cells": len(sel), "differ": differ}


def by_rounds(floor, runs=100, seed=0):
    """#30's rounds of `estimate --by --target --draw` on CFPB complaints by region and year, with betting, under a
    disagreement floor: labels needed, how often each group's final interval holds, and how often every group reached
    the target."""
    from . import bettingvalidate as BV
    old = E.MIN_DISAGREE
    E.MIN_DISAGREE = floor
    try:
        rng = np.random.default_rng(seed)
        _, data = BV.datasets()
        out = {}
        for by in ("region", "year"):
            col = data[by]
            for ans in BV.GROUP_ANSWERS:
                y = (data["truth"] == ans).astype(float)
                truth = {g: float(y[col == g].mean()) for g in set(col)}
                for model, run_id in BV.MODELS.items():
                    f = (data["models"][run_id] == ans).astype(float)
                    for t in BV.TARGETS:
                        used, held, every, done, bets = [], 0, 0, 0, 0
                        for _ in range(runs):
                            n, gs = BV.rounds(col, y, f, t, True, rng)
                            used.append(n)
                            for g in gs:
                                if g["est"]:
                                    held += True if g["est"]["exact"] else g["ci"][0] <= truth[g["g"]] <= g["ci"][1]
                                    every += 1
                                    bets += bool(g.get("interval"))
                            done += BV._met(gs, t, None)
                        out[f"{by} / {ans} / {model} / ± {round(100 * t)}"] = {
                            "labels": float(np.mean(used)), "group_coverage": held / every,
                            "reached": done / runs, "betting_share": bets / every}
        return out
    finally:
        E.MIN_DISAGREE = old


def _pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f} %"


def report(cells, verdict, costs, repro, rounds, elapsed):
    L = ["# A floor on disagreements for `estimate`'s usual interval (#52)", "",
         f"No API calls. {elapsed / 60:.1f} minutes. Candidates D = {', '.join(map(str, CANDIDATES[1:]))}; before #52, D = 0.",
         "",
         f"**Checked first.** With D = 0, #51's draws give #51's coverage in "
         f"{repro['cells'] - len(repro['differ'])} of {repro['cells']} cells.", "",
         "## The rule (issue #52)", "",
         "| D | " + " | ".join(TITLE[s] for s in SETS) + " | valid |", "|---|---|---|---|---|"]
    for D in CANDIDATES:
        v = verdict["floors"][D]
        row = [f"cells below: {len(v['sets'][s]['significantly_below'])}, mean {_pct(v['sets'][s]['mean_coverage'], 2)}, "
               f"lowest {_pct(v['sets'][s]['lowest'])}" for s in SETS]
        L.append(f"| {D}{' (before #52)' if D == 0 else ''} | " + " | ".join(row) + f" | {'yes' if v['valid'] else 'no'} |")
    chosen = verdict["chosen"]
    L += ["", f"**Outcome:** {'D = ' + str(chosen) + ' is built.' if chosen else 'no floor is valid: examined, not built.'}",
          "", "## What each floor costs", "",
          "Draws on betting, and the mean half-width as a share of D = 0's (worst cell in brackets):", "",
          "| D | " + " | ".join(TITLE[s] for s in SETS) + " |", "|---|---|---|---|"]
    for D in CANDIDATES:
        L.append(f"| {D} | " + " | ".join(
            f"{_pct(costs[D][s]['betting_share'])} on betting, width {100 * costs[D][s]['half_width_vs_today']:.0f} % "
            f"({100 * costs[D][s]['worst_half_width_vs_today']:.0f} %)" for s in SETS) + " |")
    for s in SETS:
        part = sorted((c for c in cells if c["set"] == s), key=lambda c: c["floors"][0]["covered"])[:8]
        L += ["", f"### Lowest cells with D = 0: {TITLE[s]}", "",
              "| cell | yes | median disagreements | " + " | ".join(f"D = {D}" for D in CANDIDATES) + " |",
              "|---|---|---|" + "---|" * len(CANDIDATES)]
        for c in part:
            L.append(f"| {c['name']} | {_pct(c['yes'])} | {c['disagree_median']:g} | " + " | ".join(
                _pct(c["floors"][D]["covered"] / c["draws"]) for D in CANDIDATES) + " |")
    if rounds:
        L += ["", "## `estimate --by`: #30's rounds, with D = 0 and with the chosen floor", "",
              "| query | labels, D = 0 | with the floor | groups held, D = 0 | with the floor | all reached, D = 0 | "
              "with the floor |", "|---|---|---|---|---|---|---|"]
        for q in rounds["today"]:
            a, b = rounds["today"][q], rounds["floor"][q]
            L.append(f"| {q} | {a['labels']:.0f} | {b['labels']:.0f} | {_pct(a['group_coverage'])} | "
                     f"{_pct(b['group_coverage'])} | {_pct(a['reached'], 0)} | {_pct(b['reached'], 0)} |")
    return "\n".join(L) + "\n"


def run(data="data/raw/decidesql", workers=None, out=OUT):
    t0 = time.time()
    tasks = decidesql_tasks(data) + own_tasks()
    cells = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count()) as ex:
        for i, c in enumerate(ex.map(run_cell, tasks, chunksize=1), 1):
            cells.append(c)
            if i % 50 == 0 or i == len(tasks):
                print(f"{i}/{len(tasks)} cells, {(time.time() - t0) / 60:.1f} min", flush=True)
    verdict, costs, repro = rule(cells), cost(cells), check_reproduction(cells)
    rounds = None
    if verdict["chosen"]:
        rounds = {"today": by_rounds(0), "floor": by_rounds(verdict["chosen"])}
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/results.json", "w") as f:
        json.dump({"candidates": CANDIDATES, "draws": DRAWS, "verdict": verdict, "cost": costs,
                   "reproduction": repro, "rounds": rounds,
                   "cells": [{k: v for k, v in c.items()} for c in cells]}, f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(report(cells, verdict, costs, repro, rounds, time.time() - t0))
    return out
