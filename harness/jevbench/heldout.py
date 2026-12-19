"""Held-out auto rate: the check's cut fitted on half the labels, measured on the other half (#57, no API calls)

`pgdocket check` chooses a cut on the model's own score and certifies it on the same labels: fixed-sequence testing
with Clopper-Pearson bounds is built for that, so the guarantee holds for the table the labels were drawn from. The
share of rows accepted and the precision it reports are measured on those same labels, though. This study splits the
500 labelled rows of each stored Jev check into halves at random, 1,000 times: the cut is fitted on one half, as
`check` and `calibrate` fit it, and the share accepted and its precision are measured on the other.

The rule, fixed in issue #57 before any split was run:
- the headline becomes the held-out figures: the median share accepted on the second half and its median precision,
  with 10th-90th percentiles over splits, fitted on 250 labels;
- a target's precision claim stands held out if the second halves' rows, pooled over the splits where a threshold was
  certified (total right / total accepted), have precision at or above the target.
Also reported: splits with no threshold, splits whose second half fell below the target, and the in-sample optimism
(first-half precision minus second-half precision).
"""
import json
import os

import numpy as np

from pgdocket import check as C
from pgdocket import metrics as M

CHECKS = ("check-k8s-sig", "check-k8s-feature", "check-cfpb-product")
TARGETS = (0.95, 0.9, 0.85, 0.8)
ALPHA = 0.05


def load(folder):
    """(score, correct, positives or None) from a check folder's stored answers, as `check` computes them."""
    with open(os.path.join(folder, "report.json")) as f:
        result = json.load(f)
    cfg = C.CheckConfig(**dict(result["config"], dsn=""))
    sample, answers = [], []
    with open(os.path.join(folder, "judgments.jsonl")) as f:
        for line in f:
            j = json.loads(line)
            sample.append({"label": j["label"]})
            answers.append(j["answer"])
    if cfg.kind == "choice":
        names, display = C.option_names(cfg), C.option_display(cfg)
        P = np.array([C._choice_probs(a, display) for a in answers])
        y = np.array([names.index(s["label"]) for s in sample])
        return P.max(axis=1), (P.argmax(axis=1) == y).astype(float), None, cfg
    p = np.array([float(a["noul"]) for a in answers])
    y = np.array([s["label"] == cfg.positive for s in sample], float)
    return p, y, y, cfg


def _apply(score, correct, positives, t):
    acc = score >= t
    n = int(acc.sum())
    return {"share": n / len(score), "n": n, "right": int(correct[acc].sum()),
            "precision": float(correct[acc].mean()) if n else None,
            "recall": (float((acc & (positives == 1)).sum() / max(positives.sum(), 1))
                       if positives is not None else None)}


def split_study(score, correct, positives, target, splits=1000, seed=57):
    """The cut fitted on a random half, applied to the other half, `splits` times."""
    rng = np.random.default_rng(seed)
    n = len(score)
    out = []
    for _ in range(splits):
        perm = rng.permutation(n)
        a, b = perm[: n // 2], perm[n // 2:]
        c = M.precision_threshold(score[a], correct[a], target, ALPHA)["chosen"]
        if c is None:
            out.append(None)
            continue
        t = c["threshold"]
        pa = positives[a] if positives is not None else None
        pb = positives[b] if positives is not None else None
        out.append({"threshold": t, "fit": _apply(score[a], correct[a], pa, t), "held": _apply(score[b], correct[b], pb, t)})
    return out


def summarise(rows, target):
    got = [r for r in rows if r]
    q = lambda xs, p: float(np.percentile(xs, p)) if xs else None
    s = {"splits": len(rows), "certified": len(got) / len(rows)}
    if not got:
        return s
    share = [r["held"]["share"] for r in got]
    prec = [r["held"]["precision"] for r in got if r["held"]["precision"] is not None]
    fitp = [r["fit"]["precision"] for r in got]
    right = sum(r["held"]["right"] for r in got)
    acc = sum(r["held"]["n"] for r in got)
    s.update({
        "share_median": q(share, 50), "share_p10": q(share, 10), "share_p90": q(share, 90),
        "precision_median": q(prec, 50), "precision_p10": q(prec, 10), "precision_p90": q(prec, 90),
        "precision_pooled": right / acc if acc else None,
        "below_target": float(np.mean([p < target for p in prec])) if prec else None,
        "fit_share_median": q([r["fit"]["share"] for r in got], 50),
        "fit_precision_median": q(fitp, 50),
        "optimism_mean": float(np.mean([r["fit"]["precision"] - r["held"]["precision"] for r in got
                                        if r["held"]["precision"] is not None])),
        "threshold_median": q([r["threshold"] for r in got], 50),
        "stands": (right / acc >= target) if acc else None,
    })
    if got[0]["held"]["recall"] is not None:
        s["recall_median"] = q([r["held"]["recall"] for r in got], 50)
    return s


def run(results="results", out="results/heldout", splits=1000, checks=CHECKS, targets=TARGETS,
        title="Held-out auto rate (#57)"):
    report = {"title": title, "splits": splits, "alpha": ALPHA, "checks": {}}
    for name in checks:
        score, correct, positives, cfg = load(os.path.join(results, name))
        entry = {"question": cfg.question, "kind": cfg.kind, "n": len(score), "targets": {}}
        for t in targets:
            full = M.precision_threshold(score, correct, t, ALPHA)["chosen"]
            full_row = (dict(_apply(score, correct, positives, full["threshold"]), threshold=full["threshold"])
                        if full else None)
            entry["targets"][str(t)] = {"all_500": full_row,
                                       "held_out": summarise(split_study(score, correct, positives, t, splits), t)}
        report["checks"][name] = entry
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(out, "report.md"), "w") as f:
        f.write(render(report))
    return out


def _p(x):
    return "–" if x is None else f"{100 * x:.1f} %"


def sentence(name, entry, target):
    """One target of one check in a sentence, for a terminal (the walkthrough's step A1)."""
    v = entry["targets"][str(target)]
    a, h, n = v["all_500"], v["held_out"], entry["n"]
    head = f"{name}, at ≥ {_p(target)} precision: "
    head += (f"on the {n} labels that chose the cut, it accepts {_p(a['share'])} ({_p(a['precision'])} right). "
             if a else f"on all {n} labels, no cut is certified. ")
    if "share_median" not in h:
        return head + f"Fitted on {n // 2} labels, no cut is certified in any of {h['splits']:,} splits."
    some = f" A cut was certified in {_p(h['certified'])} of them." if h["certified"] < 1 else ""
    return head + (f"Fitted on {n // 2} labels and measured on the other {n - n // 2}, a cut accepts a median "
                   f"{_p(h['share_median'])} ({100 * h['share_p10']:.1f}–{_p(h['share_p90'])} over {h['splits']:,} "
                   f"splits), {_p(h['precision_median'])} right; below {_p(target)} in {_p(h['below_target'])} of "
                   f"splits.{some}")


def render(r):
    lines = [f"# {r.get('title', 'Held-out auto rate (#57)')}", "",
             f"Each check's 500 labelled rows, split at random into halves {r['splits']:,} times. The cut is fitted "
             "on one half with `precision_threshold` (α = 0.05), as `check` and `calibrate` fit it, and measured on "
             "the other. No model calls.", ""]
    for name, e in r["checks"].items():
        lines += [f"## {name}: {e['question']}", "",
                  "| target | all 500: share · precision | held out: share, median [10th–90th] | held out: precision, "
                  "median [10th–90th] | pooled precision | splits certified | splits below target | in-sample optimism "
                  "| claim stands |",
                  "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |"]
        for t, v in e["targets"].items():
            a, h = v["all_500"], v["held_out"]
            all500 = f"{_p(a['share'])} · {_p(a['precision'])}" if a else "none certified"
            if "share_median" not in h:
                lines.append(f"| {_p(float(t))} | {all500} | – | – | – | {_p(h['certified'])} | – | – | – |")
                continue
            caught = f" · catches {_p(h['recall_median'])} of yeses" if "recall_median" in h else ""
            lines.append(
                f"| {_p(float(t))} | {all500} | {_p(h['share_median'])} [{_p(h['share_p10'])}, {_p(h['share_p90'])}]"
                f"{caught} | {_p(h['precision_median'])} [{_p(h['precision_p10'])}, {_p(h['precision_p90'])}] "
                f"| {_p(h['precision_pooled'])} | {_p(h['certified'])} | {_p(h['below_target'])} "
                f"| {100 * h['optimism_mean']:+.1f} pts | {'yes' if h['stands'] else 'no'} |")
        lines.append("")
    return "\n".join(lines)
