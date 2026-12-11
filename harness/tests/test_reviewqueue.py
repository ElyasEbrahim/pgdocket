"""`jevbench reviewqueue` (#55): the one-beta test against Clopper–Pearson, the stratified bound on review and audit
labels, and one draw. No downloaded data is needed."""
import numpy as np

from jevbench import reviewqueue as Q
from pgdocket import metrics as M


def test_the_one_beta_test_is_clopper_pearson():
    for n in (10, 58, 200, 900):
        for k in sorted({0, n // 2, int(0.9 * n), int(0.95 * n), n - 1, n}):
            for x in (0.5, 0.85, 0.9, 0.97):
                for a in (0.025, 0.05):
                    assert Q.cp_at_least(k, n, a, x) == (M.clopper_pearson_lower(k, n, a) >= x - 1e-9), (k, n, x, a)


def _ranked(n, rng, top_precision):
    """Scores falling from 1 to 0; the yes rate of each row falls with its rank."""
    p = np.linspace(1, 0, n)
    y = (rng.random(n) < np.interp(np.arange(n), [0, n], [top_precision, 0.0])).astype(int)
    return p, y


def test_with_no_stage_one_threshold_the_band_alone_certifies_the_top():
    rng = np.random.default_rng(0)
    p, y = _ranked(3000, rng, 1.0)                               # the top 10 % are right at least 90 % of the time
    rows = np.ones(len(p), bool)
    t = Q.s_threshold(p, y, rows, band=rows, audit=np.zeros(len(p), bool), t1=None)
    assert t is not None
    top = p >= t
    assert y[top].mean() >= 0.9 and top.mean() >= 0.05            # certified, and on a real share of rows
    assert M.clopper_pearson_lower(int(y[top].sum()), int(top.sum()), Q.ALPHA) >= 0.9


def test_review_labels_move_the_threshold_into_the_band_when_the_audit_vouches_for_the_accepted_rows():
    rng = np.random.default_rng(1)
    n = 4000
    p = np.linspace(1, 0, n)
    y = (p > 0.55).astype(int)                                     # every row above 0.55 is yes
    t1 = 0.8                                                       # stage 1 accepted the top 20 %
    rows = np.ones(n, bool)
    band = rows & (p < t1) & (p >= 0.2)
    acc = rows & (p >= t1)
    audit = acc & (rng.random(n) < 100 / acc.sum())
    t = Q.s_threshold(p, y, rows, band, audit, t1, lo=0.2)
    assert t is not None and 0.2 <= t < t1                         # more rows accepted than stage 1 did
    assert y[p >= t].mean() >= 0.9


def test_a_weak_audit_holds_the_threshold_back():
    rng = np.random.default_rng(2)
    n = 4000
    p = np.linspace(1, 0, n)
    y = (rng.random(n) < 0.85).astype(int)                         # 85 % precision everywhere
    t1 = 0.8
    rows = np.ones(n, bool)
    band = rows & (p < t1)
    acc = rows & (p >= t1)
    audit = acc & (rng.random(n) < 100 / acc.sum())
    assert Q.s_threshold(p, y, rows, band, audit, t1) is None


def test_no_candidate_below_the_band_whose_rows_nobody_labelled():
    """The recall threshold above the precision threshold leaves no band: rows below t₁ were answered no, unlabelled.
    The bound may not reach them, however good the audit is."""
    rng = np.random.default_rng(5)
    n = 4000
    p = np.linspace(1, 0, n)
    y = (p > 0.5).astype(int)
    t1, r1 = 0.6, 0.7
    rows = np.ones(n, bool)
    band = rows & (p >= r1) & (p < t1)                             # empty
    acc = rows & (p >= t1)
    audit = acc & (rng.random(n) < 100 / acc.sum())
    t = Q.s_threshold(p, y, rows, band, audit, t1, lo=r1)
    assert t is None or t >= t1


def test_too_few_labelled_rows_certify_nothing():
    n = 3000
    p = np.linspace(1, 0, n)
    y = np.ones(n, int)
    rows = np.ones(n, bool)
    few = np.zeros(n, bool)
    few[:40] = True                                                # 40 labelled rows, all right
    assert Q.s_threshold(p, y, rows, band=few & (p < 0.99), audit=np.zeros(n, bool), t1=None) is None


def test_one_draw_runs_and_counts_its_labels():
    rng = np.random.default_rng(3)
    n = 2000
    p = rng.beta(0.6, 0.6, n)
    y = (rng.random(n) < p).astype(int)
    out, lab = Q.draw(p, y, Q.DS.Population(p, y), np.random.default_rng(4))
    assert set(out) == {(a, s) for a in Q.ARMS for s in Q.SCOPES}
    assert out[("P", "cell")][2] == n and out[("P", "table")][2] == n // 2
    assert lab["random"] == 200 and 0 <= lab["extra"] <= n // 2 and lab["review"] >= 0


def test_pgdocket_builds_the_bound_the_study_measured():
    """pgdocket.review.threshold, fed a queue as `draw_review` stores it, chooses what the study's s_threshold chose."""
    from pgdocket import review as R
    rng = np.random.default_rng(55)
    for trial in range(60):
        n = int(rng.integers(800, 4000))
        p = np.round(rng.beta(0.7, 0.7, n), 3 if trial % 3 == 0 else 8)
        y = (rng.random(n) < np.clip(p + rng.normal(0, 0.1, n), 0, 1)).astype(int)
        rows = rng.random(n) > 0.05                                   # the stage-1 rows left out
        t1 = None if trial % 5 == 0 else float(np.quantile(p, rng.uniform(0.5, 0.95)))
        lo = None if trial % 7 == 0 else float(np.quantile(p, rng.uniform(0.05, 0.5)))
        lo_, hi = -np.inf if lo is None else lo, np.inf if t1 is None else t1
        band = rows & (p >= lo_) & (p < hi)
        acc = rows & (p >= hi)
        audit = acc & (rng.random(n) < (100 / acc.sum() if acc.any() else 0))
        study = Q.s_threshold(p, y, rows, band, audit, t1, lo_)
        cands = R.candidates(p[rows])
        acc_s = np.sort(p[acc])
        above = [int(len(acc_s) - np.searchsorted(acc_s, t, "left")) for t in cands]
        built = R.threshold(cands, above, int(acc.sum()), (p[band], y[band].astype(bool)),
                            (p[audit], y[audit].astype(bool)), t1, lo)
        assert built == study, trial
