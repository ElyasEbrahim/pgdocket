"""Thresholds from the review queue: review and audit labels (#55).

A decision in use produces labels that `calibrate` otherwise leaves out. People review the rows between the recall
threshold and the precision threshold, and an audit labels rows `auto` accepted. Drawn as one queue under one
calibration, they are a stratified sample with known probabilities: every row of the review band, and a simple random
sample of the accepted rows. That allows an exact bound with no weight on any single row (weights on single rows broke
coverage in October's test, #18).

The bound. For a candidate threshold t, the rows at or above it are two parts: the band's rows at or above t, every one
labelled, and the accepted rows, audited at random. The lower bound on precision combines each part's Clopper–Pearson
bound at α/2, weighted by the part's rows at or above t; a part with no rows gives the other all of α. A row of the
queue without a label counts as wrong. Candidates are the score quantiles accepting 1 %, 2 %, ... of the rows not
labelled before the queue, tested in calibrate's fixed sequence from the fewest rows accepted down, stopping at the
first failure, starting once 58 labelled rows are at or above the candidate. They never go below the band's lower edge:
there the rows answered "no" automatically, which nobody labelled, would be accepted too.

Chosen by `jevbench reviewqueue` by the rule fixed in #55, on DecideSQL's 269 cells (500 draws on each of two sets,
half of each cell as the table, 200 labels at random, then the band reviewed and about 100 audit labels):
- misses (the whole cell below 90 % precision) averaged 0.02–0.03 %, with no cell significantly above 5 %;
- it accepted 16.4 % of rows, against 14.8 % for the same extra labels spent at random, 1.1 times as many;
- on the 200 cells where 200 labels at random certified nothing, it certified a threshold in 27 % of draws, accepting
  1.96 % of rows: 61 % of what any threshold could, with no extra label.
"""
import math
import re

import numpy as np

from . import metrics as M

STEPS = 100                  # candidates accept 1 %, 2 %, ... of the rows
MIN_LABELLED = 58            # calibrate's start: twice the 29 rows a 90 % target needs at α = 0.05
AUDIT = 100                  # accepted rows drawn for the audit, by default
DRAWN = re.compile(r"^review queue: (band|audit) v(\d+)$")


def drawn(part, version):
    """How a CSV row of the queue says so, in its `drawn` column."""
    return f"review queue: {part} v{version}"


def parse(text):
    """(part, version) from a `drawn` column written by `drawn`, or None."""
    m = DRAWN.match((text or "").strip())
    return (m.group(1), int(m.group(2))) if m else None


def candidates(scores, steps=STEPS):
    """The candidate thresholds, from the scores of the rows the queue covers: the quantiles accepting 1 %, 2 %, ...
    of them, highest first. They depend on scores alone."""
    s = np.asarray(sorted(float(x) for x in scores), float)
    return [float(np.quantile(s, 1 - i / steps)) for i in range(1, steps + 1)] if len(s) else []


# ============================================================================== Clopper–Pearson by the incomplete beta


def _betacf(a, b, x, iters=1000):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (tiny if abs(d) < tiny else d)
    h = d
    for m in range(1, iters + 1):
        m2 = 2.0 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (tiny if abs(d) < tiny else d)
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (tiny if abs(d) < tiny else d)
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        de = d * c
        h *= de
        if abs(de - 1.0) < 3e-15:
            break
    return h


def betainc(a, b, x):
    """The regularized incomplete beta function I_x(a, b) (Numerical Recipes' continued fraction)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1.0 - x) / b


def cp_at_least(k, n, a, x):
    """True when Clopper–Pearson's one-sided lower bound from k of n at level a is at least x:
    P(Beta(k, n − k + 1) ≤ x) ≤ a. One incomplete beta, so a band of thousands of rows costs no more than fifty."""
    if x <= 0:
        return True
    if x >= 1 or k <= 0 or n <= 0:
        return False
    return betainc(float(k), float(n - k + 1), float(x)) <= a


# ============================================================================== the bound


def threshold(cands, accepted_above, accepted, band, audit, t1, lo, target=0.9, alpha=0.05):
    """The lowest candidate whose rows the bound certifies at the target, or None.

    cands: the candidates, highest first; accepted_above[i]: accepted rows at or above cands[i]; accepted: all of them;
    band: (scores, yes) for every row of the band, yes False where it has no label; audit: (scores, yes) for the accepted
    rows drawn for the audit, the same; t1: the threshold the queue was drawn under (None: nothing accepted); lo: the
    band's lower edge (None: from the bottom)."""
    lo = -math.inf if lo is None else lo
    bs = np.asarray(band[0], float)
    order = np.argsort(bs, kind="stable")
    bp = bs[order]
    by = np.concatenate([[0], np.cumsum(np.asarray(band[1], int)[order][::-1])])   # yes among the top j band rows
    ap, ay = np.asarray(audit[0], float), np.asarray(audit[1], int)
    a_total, a_yes = len(ap), int(ay.sum())
    la_all = None
    chosen, last = None, None
    for t, na_t in zip(cands, accepted_above):
        if last is not None and t == last:
            continue
        if t < lo:
            break
        nb = len(bp) - int(np.searchsorted(bp, t, "left"))
        kb = int(by[nb])
        if t1 is not None and t >= t1:                                # above t₁: only the accepted part
            above = ap >= t
            ma, ka, na = int(above.sum()), int(ay[above].sum()), int(na_t)
        else:
            ma, ka, na = a_total, a_yes, int(accepted)
        if nb + ma < MIN_LABELLED:
            continue
        last = t
        if na and nb:                                                 # both parts: t is below t₁
            if la_all is None:
                la_all = M.clopper_pearson_lower(a_yes, a_total, alpha / 2) if a_total else 0.0
            wb = nb / (nb + na)
            ok = cp_at_least(kb, nb, alpha / 2, (target - (1 - wb) * la_all) / wb)
        elif nb:
            ok = cp_at_least(kb, nb, alpha, target)
        else:
            ok = cp_at_least(ka, ma, alpha, target)
        if not ok:
            break
        chosen = t
    return chosen
