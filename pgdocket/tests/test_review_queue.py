"""The review queue's bound (#55): its exact pieces, and what it certifies. No database."""
import numpy as np

from pgdocket import metrics as M
from pgdocket import review as R


def test_drawn_and_parse_round_trip():
    assert R.parse(R.drawn("band", 3)) == ("band", 3)
    assert R.parse(R.drawn("audit", 12)) == ("audit", 12)
    assert R.parse("in band: v1 ≥ 0.5") is None and R.parse("") is None


def test_one_incomplete_beta_is_clopper_pearson():
    for n in (12, 58, 240, 1500):
        for k in sorted({0, n // 2, int(0.9 * n), int(0.96 * n), n}):
            for x in (0.5, 0.88, 0.9, 0.95):
                for a in (0.025, 0.05):
                    assert R.cp_at_least(k, n, a, x) == (M.clopper_pearson_lower(k, n, a) >= x - 1e-9), (k, n, x, a)


def _queue(p, y, t1, lo, audit_n, rng):
    """A queue as `draw_review` builds it: the band [lo, t1), every row; audit_n accepted rows at random."""
    lo_ = -np.inf if lo is None else lo
    hi = np.inf if t1 is None else t1
    band = (p >= lo_) & (p < hi)
    acc = np.flatnonzero(p >= hi)
    aud = rng.choice(acc, size=min(audit_n, len(acc)), replace=False) if len(acc) else np.array([], int)
    cands = R.candidates(p)
    acc_s = np.sort(p[acc])
    above = [int(len(acc_s) - np.searchsorted(acc_s, t, "left")) for t in cands]
    return cands, above, len(acc), (p[band], y[band].astype(bool)), (p[aud], y[aud].astype(bool))


def test_with_no_threshold_the_band_alone_certifies_the_top():
    rng = np.random.default_rng(0)
    n = 3000
    p = np.linspace(1, 0, n)
    y = rng.random(n) < np.interp(np.arange(n), [0, n], [1.0, 0.0])
    cands, above, acc, band, audit = _queue(p, y, None, None, 100, rng)
    t = R.threshold(cands, above, acc, band, audit, None, None)
    assert t is not None
    top = p >= t
    assert M.clopper_pearson_lower(int(y[top].sum()), int(top.sum()), 0.05) >= 0.9


def test_the_band_moves_the_threshold_down_when_the_audit_vouches_for_the_accepted_rows():
    rng = np.random.default_rng(1)
    n = 4000
    p = np.linspace(1, 0, n)
    y = p > 0.55
    cands, above, acc, band, audit = _queue(p, y, 0.8, 0.2, 100, rng)
    t = R.threshold(cands, above, acc, band, audit, 0.8, 0.2)
    assert t is not None and 0.2 <= t < 0.8 and y[p >= t].mean() >= 0.9


def test_unlabelled_band_rows_count_as_wrong():
    rng = np.random.default_rng(2)
    n = 4000
    p = np.linspace(1, 0, n)
    y = p > 0.55
    cands, above, acc, band, audit = _queue(p, y, 0.8, 0.2, 100, rng)
    full = R.threshold(cands, above, acc, band, audit, 0.8, 0.2)
    half = band[1].copy()
    half[::2] = False                                          # half the band left unlabelled: no
    part = R.threshold(cands, above, acc, (band[0], half), audit, 0.8, 0.2)
    assert part is None or part > full


def test_never_below_the_band_whose_lower_rows_nobody_labelled():
    rng = np.random.default_rng(3)
    n = 4000
    p = np.linspace(1, 0, n)
    y = p > 0.3                                                # every row above 0.3 is yes
    cands, above, acc, band, audit = _queue(p, y, 0.6, 0.7, 100, rng)   # recall threshold above: no band
    t = R.threshold(cands, above, acc, band, audit, 0.6, 0.7)
    assert t is None or t >= 0.6
