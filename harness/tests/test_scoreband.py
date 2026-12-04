"""`jevbench scoreband` (#53): the band, the labels drawn in it, the threshold `calibrate` would certify from them, and
the rule fixed in the issue. No downloaded data is needed."""
import numpy as np

from jevbench import scoreband as B
from pgdocket import calibration


def test_the_band_is_the_top_rows_by_score_with_ties_and_a_floor_of_n():
    p = np.r_[np.full(50, 0.9), np.full(30, 0.6), np.linspace(0.0, 0.4, 920)]   # the model says yes on 80 rows
    rows, cut = B.band(p, 1, n=100)
    assert cut <= 0.4 and len(rows) == 100                     # K = max(100, 80): the 80 yes and the next 20
    rows, cut = B.band(p, 2, n=100)
    assert len(rows) == 160 and set(range(80)) <= set(rows)     # K = 2 × 80
    rows, cut = B.band(np.r_[np.full(300, 0.95), np.full(700, 0.1)], 1, n=100)
    assert cut == 0.95 and len(rows) == 300                     # every row tied with the K-th
    rows, _ = B.band(np.full(50, 0.7), 4, n=100)
    assert len(rows) == 50                                      # at most every row


def test_a_band_of_n_rows_or_fewer_is_labelled_whole():
    p = np.linspace(0, 0.6, 1000)                               # the model says yes on 167 rows: K = 200
    rows, _ = B.band(p, 1, n=200)
    rng = np.random.default_rng(0)
    assert len(rows) == 200 and sorted(B.labels("B1", p, rows, rng, n=200)) == sorted(rows)
    big = np.arange(500)
    got = B.labels("B2", p, big, rng, n=200)
    assert len(got) == len(set(got)) == 200 and set(got) <= set(big)


def test_the_threshold_is_calibrates_and_says_why_there_is_none():
    rng = np.random.default_rng(4)
    y = (rng.random(3000) < 0.5).astype(int)
    p = np.clip(np.where(y == 1, 0.85, 0.2) + rng.normal(0, 0.15, 3000), 0, 1)
    idx = rng.choice(3000, 200, replace=False)
    thr, why = B.threshold(p, y, idx)
    cal = calibration.fit({"kind": "noul", "question": "q"}, [{"noul": float(x)} for x in p[idx]],
                          [bool(v) for v in y[idx]], 0.9, 0.05)
    assert thr is not None and thr == cal["threshold"] and why is None
    assert B.threshold(p, y, idx[:40]) == (None, "too few")      # 40 labels: never 58 accepted
    y0 = np.zeros(3000, int)
    assert B.threshold(p, y0, idx) == (None, "short")            # nothing is yes: the first test fails


def _row(name, miss, acc_rows, draws=500, rows=1000, achievable=0.03):
    r = {"name": name, "domain": "vehicles", "draws": draws, "rows": rows, "achievable": achievable}
    for arm in B.ARMS:
        for s in B.SETS:
            r[f"{arm}_{s}"] = {"claims": 400, "miss": miss.get(arm, 0), "acc_rows": acc_rows.get(arm, 0) * draws,
                               "too_few": 0, "short": 100}
    return r


def test_the_rule_builds_the_valid_band_that_accepts_most_if_it_reaches_half():
    never = {f"r{i}" for i in range(200)}
    rows = [_row(f"r{i}", {"B4": 40}, {"U": 0, "B1": 12, "B2": 20, "B4": 25}) for i in range(200)]
    rows += [_row(f"c{i}", {}, {"U": 500, "B1": 400, "B2": 450, "B4": 480}) for i in range(69)]
    v = B.rule(rows, never)
    assert v["arms"]["B4"]["valid"] is False                    # 8 % misses on average
    assert v["chosen"] == "B2"                                  # 2.0 % of rows ≥ half of 3 %
    rows = [_row(f"r{i}", {}, {"B1": 10, "B2": 12, "B4": 14}) for i in range(200)]
    assert B.rule(rows, never)["chosen"] is None                # 1.4 % < 1.5 %: examined, not built
