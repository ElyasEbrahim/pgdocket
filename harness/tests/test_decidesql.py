"""`jevbench decidesql` (#51): DecideSQL's calibration as reimplemented, pgdocket's side as the package does it, and
the rule fixed in the issue. No downloaded data is needed."""
import json
import math

import numpy as np

from jevbench import decidesql as D
from pgdocket import calibration
from pgdocket import metrics as M


def _cell(n=2000, seed=0, prevalence=0.3):
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < prevalence).astype(int)
    p = 1 / (1 + np.exp(-(2.5 * (2 * y - 1) + rng.normal(0, 1.5, n))))
    return p, y


def test_platt_solves_the_problem_it_states():
    p, y = _cell(300)
    w = np.random.default_rng(1).uniform(1, 9, len(p))
    a, b = D.ds_platt(p, y, w)
    x = D.ds_logit(p)
    q = D.ds_sigmoid(a * x + b)
    grad = np.array([np.dot(w * (q - y), x) + a, np.sum(w * (q - y))])   # of Σ w·logloss + a²/2
    assert np.abs(grad).max() < 1e-6 * np.sum(w)


def test_platt_refuses_one_class_and_the_draw_then_keeps_the_deciders_probability():
    p = np.linspace(0.01, 0.99, 400)
    try:
        D.ds_platt(p[:10], np.zeros(10))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    out = D.ds_draw(p, np.zeros(400, int), np.random.default_rng(0))
    assert out["method"] == "no map"
    assert math.isclose(out["lo"] + out["hi"], 2 * p.sum())


def test_stratified_draw_takes_forty_from_each_fifth_with_inverse_weights():
    p = np.random.default_rng(0).random(1000)
    idx, w = D.ds_stratified(p, 200, np.random.default_rng(1))
    assert len(idx) == len(set(idx)) == 200
    rank = np.argsort(np.argsort(p, kind="stable"), kind="stable")
    assert np.bincount(rank[idx] // 200).tolist() == [40] * 5
    assert np.allclose(w, 5.0) and math.isclose(w.sum(), 1000)


def test_expected_precision_rule_takes_the_largest_set_that_reads_the_target():
    q = np.array([0.99, 0.95, 0.95, 0.9, 0.8, 0.2])
    y = np.array([1, 1, 0, 1, 1, 0])
    # sets: {.99} 0.99; {.99,.95,.95} 0.963; +.9 0.948; +.8 0.918; +.2 0.798: the largest reading 0.90 has 5 rows
    assert D.expected_precision_set(q, y) == (5, 4)
    assert D.expected_precision_set(np.array([0.5, 0.4]), np.array([1, 0])) == (0, 0)


def test_recall_estimate_rule_keeps_the_smallest_set_that_reads_the_target():
    q = np.array([0.9, 0.8, 0.1, 0.1, 0.05])
    y = np.array([1, 1, 1, 0, 0])
    # Σq = 1.95; {.9,.8} reads 0.87, {.9,.8,.1,.1} reads 0.97 (ties go together)
    assert D.recall_estimate_set(q, y) == (4, 3)


def test_view_decides_as_pgdocket_does_row_by_row():
    p, y = _cell(3000, seed=2)
    pop = D.Population(p, y)
    spec = D.SPEC
    for cal in ({"threshold": 0.8, "threshold_on": "raw score", "recall_threshold": 0.05, "a": 1.0, "b": 0.0},
                {"threshold": None, "threshold_on": "raw score", "recall_threshold": 0.2, "a": 1.0, "b": 0.0},
                {"threshold": 0.3, "threshold_on": "raw score", "recall_threshold": 0.6, "a": 1.0, "b": 0.0},
                {"threshold": 0.9, "threshold_on": "raw score", "a": 1.0, "b": 0.0}):
        ans = [{"noul": float(x)} for x in p]
        auto = np.array([calibration.auto(a, spec, cal) for a in ans])
        yes = np.array([calibration.view_answer(a, spec, cal) == "yes" for a in ans])
        acc, acc_yes, dis, dis_yes = D.view(cal, pop)
        assert acc == int((auto & yes).sum()) and acc_yes == int(y[auto & yes].sum())
        assert dis == int((auto & ~yes).sum()) and dis_yes == int(y[auto & ~yes].sum())


def test_pgdocket_draw_uses_its_own_fit_on_200_random_labels():
    p, y = _cell(3000, seed=3)
    pop = D.Population(p, y)
    out = D.pg_draw(p, y, pop, np.random.default_rng(7))
    idx = np.random.default_rng(7).choice(3000, size=200, replace=False)
    cal = calibration.fit(D.SPEC, [{"noul": float(x)} for x in p[idx]], [bool(v) for v in y[idx]], 0.9, 0.05,
                          recall_target=0.9)
    assert (out["acc"], out["acc_yes"], out["dis"], out["dis_yes"]) == D.view(cal, pop)


def test_count_follows_docket_estimate_normal_above_the_floor_betting_below():
    p, y = _cell(3000, seed=4)
    idx = np.random.default_rng(0).choice(3000, size=200, replace=False)
    lo, hi, method = D.pg_count(p, y, idx)
    assert method == "normal" and lo < y.sum() < hi
    rare_y = np.zeros(3000, int)
    rare_y[:30] = 1                                     # 1 % yes: a few labelled rows with the answer at most
    rare_p = np.where(rare_y == 1, 0.9, 0.1)
    lo, hi, method = D.pg_count(rare_p, rare_y, idx)
    assert method == "betting" and lo <= 30 <= hi


def test_memoised_bound_gives_the_same_values():
    raw = M.clopper_pearson_lower.__wrapped__ if hasattr(M.clopper_pearson_lower, "cache_info") else M.clopper_pearson_lower
    D._fast()
    for k, n in ((0, 10), (5, 10), (57, 60), (180, 200)):
        assert M.clopper_pearson_lower(k, n, 0.05) == raw(k, n, 0.05)


def test_products_text_is_built_as_decidesqls_builder_builds_it():
    assert D.product_text("Five Stars", "Works great.<br />Would  buy again") == "Works great.\nWould buy again"
    assert D.product_text("Solid  cable", " Fine\tcable ") == "Solid cable\nFine cable"
    assert D.product_text(None, "x") == "x"
    lines = [json.dumps({"rating": 5.0, "title": "", "text": "a" * 40}),
             json.dumps({"rating": 1.0, "title": "", "text": "b" * 40}),
             json.dumps({"rating": 2.0, "title": "", "text": "b" * 40}),        # same text, both negative: kept
             json.dumps({"rating": 4.0, "title": "", "text": "c" * 40}),
             json.dumps({"rating": 1.0, "title": "", "text": "c" * 40}),        # same text, labels differ: left out
             json.dumps({"rating": 5.0, "title": "", "text": "short"})]
    keys = {D.text_key(s * 40) for s in "abc"}
    labels, conflicts = D.product_labels(lines, keys)
    assert labels == {D.text_key("a" * 40): (1, 0), D.text_key("b" * 40): (0, 1)}
    assert conflicts == [D.text_key("c" * 40)]


def test_movies_keep_the_first_review_that_passes_the_builders_filters():
    long = "x" * 40
    rows = [{"reviewId": "1", "reviewText": "too short", "scoreSentiment": "POSITIVE"},
            {"reviewId": "1", "reviewText": long, "scoreSentiment": "NEGATIVE"},
            {"reviewId": "1", "reviewText": long + "y", "scoreSentiment": "POSITIVE"},
            {"reviewId": "2", "reviewText": long, "scoreSentiment": ""},
            {"reviewId": "3", "reviewText": long, "scoreSentiment": "POSITIVE"}]
    assert D.movie_reviews(rows, {1, 2, 3}) == {1: (long, 0), 3: (long, 1)}


def test_achievable_counts_the_best_thresholds():
    p = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.1])
    y = np.array([1, 1, 1, 1, 0, 0])
    acc, dis = D.achievable(p, y)
    assert math.isclose(acc, 4 / 6)                    # {p ≥ .6} is all yes; {p ≥ .5} is 4 of 5, below 90 %
    assert math.isclose(dis, 2 / 6)                    # keeping {p ≥ .6} keeps every yes; {p ≥ .7} keeps 3 of 4


def _sums(miss_pg=0, miss_ds=0, cover_pg=500, cover_ds=500, n=269):
    c = {"domain": "d", "atom": "a", "decider": "x", "family": "f", "ref": "data", "rows": 1000, "yes": 100,
         "draws": 500, "achievable_accept": 0.1, "achievable_dismiss": 0.5}
    for s, miss, cover in (("pg", miss_pg, cover_pg), ("ds", miss_ds, cover_ds)):
        c.update({f"{s}_acc_claims": 400, f"{s}_acc_miss": miss, f"{s}_acc_rows": 400 * 80, f"{s}_dis_claims": 400,
                  f"{s}_dis_miss": miss, f"{s}_dis_rows": 400 * 400, f"{s}_covered": cover, f"{s}_none": 0,
                  f"{s}_width": 500 * 30.0, f"{s}_methods": {}})
    return [dict(c, decider=f"x{i}") for i in range(n)]


def test_the_rule_is_the_one_fixed_in_the_issue():
    ok = D.rule(_sums(miss_pg=20, miss_ds=10, cover_pg=476, cover_ds=476))      # 4 % misses, 95.2 % cover
    assert ok["guarantees_hold"] and not ok["decidesql"]["gap"]
    assert not D.rule(_sums(miss_pg=26))["guarantees_hold"]                       # 5.2 % on average
    assert not D.rule(_sums(cover_pg=468))["guarantees_hold"]                     # 93.6 % on average
    one_bad = _sums(miss_pg=10)
    one_bad[0]["pg_acc_miss"] = 60                                                # 12 % in one cell of 269
    r = D.rule(one_bad)
    assert r["pgdocket"]["precision"]["mean_miss"] < 0.05 and not r["guarantees_hold"]
    assert D.rule(_sums(miss_ds=51))["decidesql"]["gap"]                         # 10.2 % > 10 %
    assert D.rule(_sums(cover_ds=449))["decidesql"]["gap"]                       # 89.8 % < 90 %
