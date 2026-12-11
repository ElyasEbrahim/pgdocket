"""`jevbench clusters` (#54): the numerics, the fixed sequences the cluster arms share with pgdocket, the two
threshold bounds, the cluster-robust count and the split. No downloaded data is needed."""
import math

import numpy as np

from jevbench import clusters as K
from pgdocket import estimate as E
from pgdocket import metrics as M


def test_the_incomplete_beta_matches_closed_forms_on_both_paths():
    a = np.array([2.0, 7.0, 1.0, 40.0, 3.5, 12.0])
    b = np.array([3.0, 1.0, 5.0, 2.0, 0.5, 9.0])
    x = np.array([0.5, 0.9, 0.3, 0.95, 0.7, 0.4])
    vec = K.betainc(a, b, x)                                   # six values: the vectorised path
    one = np.array([K.betainc(u, v, w)[0] for u, v, w in zip(a, b, x)])   # one at a time: the plain-float path
    assert np.allclose(vec, one, rtol=1e-12, atol=1e-14)
    assert math.isclose(vec[0], 11 / 16, rel_tol=1e-12)        # I_0.5(2, 3)
    assert math.isclose(vec[1], 0.9 ** 7, rel_tol=1e-12)       # I_x(a, 1) = x^a
    assert math.isclose(vec[2], 1 - 0.7 ** 5, rel_tol=1e-12)   # I_x(1, b) = 1 − (1 − x)^b
    assert np.allclose(K.betainc(a, b, x), 1 - K.betainc(b, a, 1 - x), atol=1e-13)


def test_student_t_quantiles():
    T = K.t_table()
    for df, q in ((1, 6.313752), (2, 2.919986), (10, 1.812461), (30, 1.697261), (120, 1.657651)):
        assert abs(T[df] - q) < 2e-6
    assert T[200] > 1.6448536                                  # above the normal quantile, approaching it


def test_the_fixed_sequences_are_pgdocket_s_own():
    """With Clopper–Pearson as the test, the arms' sequences choose exactly what calibrate's functions choose."""
    rng = np.random.default_rng(54)
    for trial in range(40):
        n = 200
        s = np.round(rng.beta(2, 2, n), 2 if trial % 2 else 6)  # ties on half the trials
        y = (rng.random(n) < np.clip(s + rng.normal(0, 0.15, n), 0, 1)).astype(int)
        cands = K.precision_candidates(s)
        mine = K.precision_by(cands, [K.cp_passes(y[a].sum(), a.sum()) for _, a in cands])
        theirs = M.precision_threshold(s, y.astype(float), K.TARGET, K.ALPHA)["chosen"]
        assert mine == (theirs["threshold"] if theirs else None)
        pos = y.astype(bool)
        mine = K.recall_by(s, pos, lambda d: K.cp_passes(pos.sum() - d, pos.sum()))
        theirs = M.recall_threshold(s, pos, K.TARGET, K.ALPHA)["chosen"]
        assert mine == (theirs["threshold"] if theirs else None)


def test_korn_graubard_with_one_row_per_cluster_is_clopper_pearson_give_or_take_a_row():
    """Every row its own cluster: the design effect is n / (n − 1), so the bound is Clopper–Pearson's on one row less.
    It is never more generous, and needs at most two more right rows to certify."""
    for n in (58, 120, 200):
        cp = [k for k in range(n + 1) if K.cp_passes(k, n)]
        kg = [k for k in range(n + 1)
              if K.kg_passes([(np.r_[np.ones(k), np.zeros(n - k)], np.ones(n))])[0]]
        assert kg and set(kg) <= set(cp) and min(kg) - min(cp) <= 2


def test_korn_graubard_widens_when_errors_share_clusters():
    """100 rows in 10 clusters of 10, 96 right. Spread over the clusters, the bound certifies 90 %; with every error in
    one cluster, it shouldn't."""
    n_c = np.full(10, 10.0)
    spread = np.array([10, 10, 10, 10, 10, 10, 9, 9, 9, 9], float)
    heaped = np.array([10, 10, 10, 10, 10, 10, 10, 10, 10, 6], float)
    assert K.cp_passes(96, 100)
    assert K.kg_passes([(spread, n_c)])[0]
    assert not K.kg_passes([(heaped, n_c)])[0]
    assert not K.kg_passes([(np.array([60.0]), np.array([60.0]))])[0]   # one cluster: no degrees of freedom


def test_the_cluster_bootstrap_bound():
    rng = np.random.default_rng(1)
    C = 120
    W = rng.multinomial(C, np.full(C, 1 / C), size=K.BOOT).astype(float)
    n_c = np.ones(C)
    assert K.cb_passes(W, n_c[:, None], n_c[:, None])[0]                      # 120 of 120 right
    low = (np.arange(C) % 5 != 0).astype(float)                              # 80 % right
    assert not K.cb_passes(W, low[:, None], n_c[:, None])[0]
    big = np.zeros(C)
    big[0], n_big = 0, np.r_[100.0, np.ones(C - 1)]                          # one cluster of 100 rows, all wrong
    right = np.r_[0.0, np.ones(C - 1)]
    assert not K.cb_passes(W, right[:, None], n_big[:, None])[0]
    assert not K.cb_passes(W, np.zeros((C, 1)), np.zeros((C, 1)))[0]         # nothing to divide by counts as 0


def test_the_table_at_labelling_time_is_whole_clusters_up_to_a_quarter():
    rng = np.random.default_rng(3)
    sizes = rng.integers(1, 60, 200)
    codes = np.repeat(np.arange(200), sizes)
    cell = {"p": np.zeros(len(codes)), "date": np.zeros(len(codes))}
    for i in range(50):
        mask = K.table_rows(cell, "primary", codes, 200, np.random.default_rng(i))
        inside = np.unique(codes[mask])
        assert all(mask[codes == c].all() for c in inside[:5])                # whole clusters
        assert mask.sum() >= 0.25 * len(codes)
        assert min(mask.sum() - sizes[c] for c in inside) < 0.25 * len(codes)   # dropping any one falls short
    dated = {"p": np.zeros(400), "date": np.arange(400.0)[::-1]}
    mask = K.table_rows(dated, "date", np.zeros(400, int), 1, rng)
    assert mask.sum() == 100 and mask[-100:].all()                            # the earliest quarter by date


def test_cluster_robust_counts_match_ppi_without_clusters_and_widen_with_them():
    rng = np.random.default_rng(5)
    rows = 4000
    y = (rng.random(rows) < 0.3).astype(int)
    p = np.where(rng.random(rows) < 0.85, y, 1 - y) * 0.8 + 0.1               # right on 85 % of rows
    idx = rng.choice(rows, 200, replace=False)
    lo, hi, method = K.cr_count(p, y, idx, np.arange(rows), rows)            # every row its own cluster
    f = (p >= 0.5).astype(float)
    mask = np.ones(rows, bool)
    mask[idx] = False
    r = E.ppi_share(f[mask], f[idx], y[idx])
    assert method == "normal"
    assert abs((lo + hi) / 2 / rows - r["estimate"]) < 0.01
    assert 0.85 < (hi - lo) / rows / (r["ci_high"] - r["ci_low"]) < 1.15
    codes = np.repeat(np.arange(40), rows // 40)                               # 40 clusters of 100 rows ...
    wrong = np.isin(codes, np.arange(8))                       # ... the model says yes on every row of 8 of them
    p2 = np.where(wrong, 1, y) * 0.8 + 0.1                     # and is right on the other 32
    lo2, hi2, _ = K.cr_count(p2, y, idx, codes, 40)
    f2 = (p2 >= 0.5).astype(float)
    r2 = E.ppi_share(f2[mask], f2[idx], y[idx])
    assert (hi2 - lo2) / rows > 1.25 * (r2["ci_high"] - r2["ci_low"])        # 1.37 times as wide here
