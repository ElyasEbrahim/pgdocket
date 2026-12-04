import math

import numpy as np
import pytest

from pgdocket import groups
from pgdocket.estimate import norm_ppf, ppi_share

Z = norm_ppf(0.975)


def _counts(f, y, lab):
    f, y, lab = (np.asarray(x) for x in (f, y, lab))
    return {"n": int(lab.sum()), "k": int(y[lab].sum()), "sf_l": int(f[lab].sum()), "syf": int((f * y)[lab].sum()),
            "nu": int((~lab).sum()), "sf_u": int(f[~lab].sum())}


def _group(g, f, y, lab):
    return groups.sums(g, np.ones(len(f)), f, y, lab, lab)


def _sample(rng, N, share, agree, n_labels, flip_to_one=0.0):
    """N rows with the answer at `share`; the model agrees with the truth on `agree` of them, and also says yes on
    `flip_to_one` of the true noes (a systematic over-count)."""
    y = (rng.random(N) < share).astype(int)
    f = np.where(rng.random(N) < agree, y, 1 - y)
    f = np.where((y == 0) & (rng.random(N) < flip_to_one), 1, f)
    lab = np.zeros(N, bool)
    lab[rng.choice(N, n_labels, replace=False)] = True
    return f, y, lab


def test_ppi_binary_is_estimate_ppi_share_from_counts():
    rng = np.random.default_rng(1)
    for _ in range(25):
        N = int(rng.integers(60, 600))
        f, y, lab = _sample(rng, N, rng.uniform(0.1, 0.9), 0.8, int(rng.integers(20, N // 2)))
        c = _counts(f, y, lab)
        got = groups.ppi_binary(c["n"], c["k"], c["sf_l"], c["syf"], c["nu"], c["sf_u"])
        ref = ppi_share(f[~lab], f[lab], y[lab])
        if ref["estimate"] is None:
            assert got is None
            continue
        assert got["theta"] == pytest.approx(ref["estimate"], rel=1e-12)
        assert got["se"] == pytest.approx(ref["se"], rel=1e-9)
        assert got["lam"] == pytest.approx(ref["lam"], rel=1e-12, abs=1e-15)


def test_every_row_labelled_is_exact_and_too_few_labels_is_no_estimate():
    assert groups.ppi_binary(3, 1, 1, 1, 0, 0) == {"theta": 1 / 3, "se": 0.0, "lam": 0.0, "res_var": 0.0, "exact": True}
    assert groups.ppi_binary(40, 0, 3, 0, 100, 9) is None          # no labelled row with the answer
    assert groups.ppi_binary(1, 1, 1, 1, 100, 9) is None


def test_plan_pilots_unknown_groups_and_sizes_the_rest_from_their_own_disagreement():
    rng = np.random.default_rng(2)
    big = _group("big", *_sample(rng, 5000, 0.3, 0.9, 400))
    noisy = _group("noisy", *_sample(rng, 800, 0.3, 0.6, 100))
    new = _group("new", *_sample(rng, 300, 0.3, 0.9, 5))
    tiny = _group("tiny", *_sample(rng, 12, 0.3, 0.9, 2))
    gs = groups.summarise([big, noisy, new, tiny], Z)
    p = {r["group"]: r for r in groups.plan(gs, 0.05, Z)["groups"]}
    assert p["new"]["kind"] == "pilot" and p["new"]["need"] == groups.PILOT
    assert p["tiny"]["kind"] == "exact" and p["tiny"]["need"] == 12            # label all 12: the share is then exact
    for name in ("big", "noisy"):
        g = next(x for x in gs if x["g"] == name)
        if Z * g["est"]["se"] <= 0.05:
            assert p[name]["need"] == g["n"]                                   # there already
            continue
        width = max(math.ceil(Z * Z * g["est"]["res_var"] / 0.05 ** 2), math.ceil(g["n"] * (Z * g["est"]["se"] / 0.05) ** 2),
                    math.ceil(1.1 * g["n"]))
        assert min(g["k"], g["n"] - g["k"]) >= 10 and p[name]["need"] == width          # past the floor: the width
    assert p["big"]["more"] == 0 and p["noisy"]["more"] > 0   # labels go where the model disagrees with people
    assert groups.plan(gs, 0.05, Z)["uniform"] is None                        # can't compare before the pilots


def test_plan_compares_with_labels_drawn_across_the_table():
    rng = np.random.default_rng(3)
    gs = groups.summarise([_group("a", *_sample(rng, 9000, 0.3, 0.9, 300)),
                           _group("b", *_sample(rng, 1000, 0.3, 0.9, 100))], Z)
    p = groups.plan(gs, 0.03, Z)
    need = {r["group"]: r["need"] for r in p["groups"]}
    assert p["uniform"] == min(10000, max(math.ceil(need["a"] * 10000 / 9000), math.ceil(need["b"] * 10000 / 1000)))
    assert p["uniform"] > p["need"]


def test_a_group_the_model_gets_systematically_wrong_is_flagged():
    rng = np.random.default_rng(4)
    fair = [_group(f"g{i}", *_sample(rng, 2000, 0.2, 0.92, 300)) for i in range(4)]
    skewed = _group("skewed", *_sample(rng, 2000, 0.2, 0.92, 300, flip_to_one=0.25))   # over-counts by ~20 points
    flags = groups.systematic(groups.summarise(fair + [skewed], Z))
    assert [f["group"] for f in flags] == ["skewed"] and flags[0]["bias"] > 0.1
    assert groups.systematic(groups.summarise(fair, Z)) == []


def test_all_groups_is_the_size_weighted_estimate():
    rng = np.random.default_rng(5)
    gs = groups.summarise([_group("a", *_sample(rng, 3000, 0.3, 0.9, 200)),
                           _group("b", *_sample(rng, 1000, 0.6, 0.9, 200))], Z)
    o = groups.combine(gs, Z)
    assert o["theta"] == pytest.approx(0.75 * gs[0]["est"]["theta"] + 0.25 * gs[1]["est"]["theta"])
    assert o["se"] == pytest.approx(math.hypot(0.75 * gs[0]["est"]["se"], 0.25 * gs[1]["est"]["se"]))
    unlabelled = _group("c", np.r_[np.ones(10), np.zeros(40)], np.zeros(50), np.zeros(50, bool))
    assert groups.combine(gs + groups.summarise([unlabelled], Z), Z) is None


def test_render_names_the_flagged_group_and_the_saving():
    rng = np.random.default_rng(6)
    gs = groups.summarise([_group(f"g{i}", *_sample(rng, 2000, 0.2, 0.92, 300)) for i in range(3)]
                          + [_group("skewed", *_sample(rng, 2000, 0.2, 0.92, 300, flip_to_one=0.25))], Z)
    r = {"name": "t", "by": "region", "answer": "billing", "level": 0.95, "where": None, "groups": gs,
         "overall": groups.combine(gs, Z), "systematic": groups.systematic(gs), "plan": groups.plan(gs, 0.02, Z)}
    out = groups.render(r)
    assert "by region" in out and "overstates 'billing'" in out and "in skewed" in out
    assert "drawn at random across all groups instead, about" in out and "all groups" in out


# ---------------------------------------------------------------- weighted shares (#26)
def _skewed(rng, N, share=0.3, agree=0.9, sigma=2.0):
    """N rows with lognormal weights (a few rows hold much of the total), the answer at `share` and a model that agrees
    with the truth on `agree` of them, more often wrong on heavy rows than on light ones."""
    w = np.ceil(rng.lognormal(0, sigma, N))
    y = (rng.random(N) < share).astype(int)
    wrong = rng.random(N) > np.where(w > np.median(w), agree - 0.05, agree)
    return w, np.where(wrong, 1 - y, y), y


def test_unit_weights_are_the_unweighted_estimate():
    rng = np.random.default_rng(10)
    f, y, lab = _sample(rng, 800, 0.3, 0.85, 120)
    c = _counts(f, y, lab)
    assert groups.estimate_group(_group("g", f, y, lab)) == pytest.approx(
        groups.ppi_binary(c["n"], c["k"], c["sf_l"], c["syf"], c["nu"], c["sf_u"]))


def test_rows_heavier_than_every_unlabelled_row_count_exactly():
    rng = np.random.default_rng(11)
    w = np.r_[500.0, 400.0, np.ones(398)]
    f, y, _ = _sample(rng, 400, 0.3, 0.9, 1)
    y[:2], f[:2] = 1, 0                                        # the model misses both heavy rows
    labelled = np.zeros(400, bool)
    labelled[rng.choice(np.arange(2, 400), 120, replace=False)] = True
    uniform = labelled.copy()
    labelled[:2] = True                                        # labelled by hand: exact, never a sample
    g = groups.summarise([groups.sums("g", w, f, y, labelled, uniform)], Z)[0]
    rest = groups.estimate_group(groups.sums("g", w[2:], f[2:], y[2:], labelled[2:], uniform[2:]))
    assert g["c_n"] == 2 and g["labels"] == 122 and g["exact_share"] == pytest.approx(900 / w.sum())
    assert g["est"]["theta"] == pytest.approx((900 + w[2:].sum() * rest["theta"]) / w.sum())
    assert g["est"]["se"] == pytest.approx(w[2:].sum() / w.sum() * rest["se"])


def test_random_labels_cannot_vouch_for_an_unlabelled_heavy_row():
    rng = np.random.default_rng(12)
    w = np.r_[1500.0, np.ones(1999)]                           # one row holds 43 % of the weight
    f, y, lab = _sample(rng, 2000, 0.3, 0.9, 600)
    lab[0] = False
    g = groups.summarise([groups.sums("g", w, f, y, lab, lab)], Z)[0]
    assert min(g["effective"]) >= 10 and g["heaviest"] > Z * g["est"]["se"] and not g["reliable"]
    lab[0] = True
    g = groups.summarise([groups.sums("g", w, f, y, lab, lab)], Z)[0]
    assert g["c_n"] == 1 and g["reliable"]


def test_rows_drawn_by_weight_cover_a_skewed_sum():
    rng = np.random.default_rng(13)
    w, f, y = _skewed(rng, 2000)
    truth = (w * y).sum() / w.sum()
    hits, flagged = [], 0
    for _ in range(300):
        u = rng.random(2000)
        lab = np.zeros(2000, bool)
        lab[np.argsort(u / w)[:200]] = True                    # the first 200 of the ranking by u / w
        g = groups.summarise([groups.sums("g", w, f, y, lab, np.zeros(2000, bool), u)], Z)[0]
        assert g["method"] == "weight" and g["labels"] == 200
        if g["reliable"]:
            hits.append(g["ci"][0] <= truth <= g["ci"][1])
        else:
            flagged += 1
    assert np.mean(hits) >= 0.92 and flagged < 30


def test_every_row_drawn_by_weight_is_exact():
    rng = np.random.default_rng(14)
    w, f, y = _skewed(rng, 60)
    g = groups.summarise([groups.sums("g", w, f, y, np.ones(60, bool), np.zeros(60, bool), rng.random(60))], Z)[0]
    assert g["est"]["exact"] and g["est"]["theta"] == pytest.approx((w * y).sum() / w.sum())


def test_a_weighted_plan_pilots_then_walks_down_the_ranking():
    rng = np.random.default_rng(15)
    w, f, y = _skewed(rng, 3000)
    u = rng.random(3000)
    lab, none = np.zeros(3000, bool), np.zeros(3000, bool)
    order = np.argsort(u / w)
    ranking = lambda: [(float(u[i] / w[i]), float(w[i]), bool(lab[i]), int(i)) for i in order]
    kinds = []
    for _ in range(8):
        g = groups.summarise([groups.sums(groups.ALL, w, f, y, lab, none, u)], Z)[0]
        thr = g["weight"] * 0.03 / (2 * Z * math.sqrt(g["judged"]))
        top = {"thr": thr, "rows": sorted(((float(a), int(b)) for a, b in zip(w, f) if a >= thr), reverse=True)}
        p = groups.plan([g], 0.03, Z, {groups.ALL: top})["groups"][0]
        kinds.append(p["kind"])
        if not p["draw"]:
            break
        keys, out = groups.walk(ranking(), p["draw"])
        assert not out and set(keys).isdisjoint(np.flatnonzero(lab))
        if kinds == ["pilot"]:
            assert w[keys].max() == w.max()                    # the heaviest row is certain to be drawn
        lab[keys] = True
    assert kinds[0] == "pilot" and kinds[-1] == "target" and p["draw"] == 0 and p["more"] == 0
    assert g["method"] == "weight" and g["reliable"] and Z * g["est"]["se"] <= 0.03 and g["labels"] < 1500


def test_walk_counts_rows_drawn_not_rows_certain():
    # weights 100 and 1s: the heavy row is certain once ξ ≥ 1/100, so it doesn't count towards the rows drawn
    ranking = [(0.001, 100.0, False, "heavy")] + [(0.01 * (i + 1), 1.0, i < 2, f"r{i}") for i in range(10)]
    keys, out = groups.walk(ranking, 3)
    assert keys == ["heavy", "r2"] and not out
    keys, out = groups.walk(ranking, 50)
    assert out and len(keys) == 9


def test_prn_is_stable_and_uniform():
    assert groups.prn("42") == groups.prn("42") != groups.prn("42", seed="2")
    u = np.array([groups.prn(str(i)) for i in range(20000)])
    assert 0 < u.min() and u.max() < 1 and abs(u.mean() - 0.5) < 0.01


def test_render_names_the_heavy_row_and_how_labels_were_drawn():
    rng = np.random.default_rng(16)
    w = np.r_[1500.0, np.ones(1999)]
    f, y, lab = _sample(rng, 2000, 0.3, 0.9, 600)
    lab[0] = False
    gs = groups.summarise([groups.sums(groups.ALL, w, f, y, lab, lab, rng.random(2000))], Z)
    r = {"name": "t", "by": None, "answer": "billing", "level": 0.95, "where": None, "weight": "amount", "groups": gs,
         "overall": None, "systematic": [], "plan": None}
    out = groups.render(r)
    assert "each counted by amount" in out and "at random" in out
    assert "an unlabelled row holds 42.9 % of the weight" in out and "Draw by weight" in out


def test_a_group_just_short_of_its_target_asks_for_more_labels():
    """The plan's own formula (z² · residual variance / target²) leaves out the model's spread on the unlabelled rows,
    which the interval counts: a group a little over its target could be told it had enough (#30). It now asks for
    n · (half-width / target)², and at least a tenth more."""
    rng = np.random.default_rng(36)
    g = groups.summarise([_group("g", *_sample(rng, 2000, 0.12, 0.9, 200))], Z)[0]
    hw = Z * g["est"]["se"]
    target = 0.97 * hw                                      # just out of reach
    assert g["reliable"] and math.ceil(Z * Z * g["est"]["res_var"] / target ** 2) <= g["n"] + 25
    p = groups.plan([g], target, Z)["groups"][0]
    assert p["kind"] == "target" and p["more"] >= max(20, math.ceil(g["n"] * (hw / target) ** 2) - g["n"])


def test_a_group_below_the_floor_asks_for_the_rows_it_still_misses():
    """229 labels holding 8 rows with the answer: the share alone (about 5 %) says 200 labels give 10, but these give 8.
    The plan asks for the 2 still missing on top of the labels so far, with or without betting (#30: it said enough)."""
    rng = np.random.default_rng(37)
    N = 984
    y = np.zeros(N, int)
    y[:44] = 1
    f = np.where(rng.random(N) < 0.97, y, 1 - y)
    lab = np.zeros(N, bool)
    lab[np.r_[np.arange(8), 44 + rng.choice(N - 44, 221, replace=False)]] = True
    g = groups.summarise([_group("g", f, y, lab)], Z)[0]
    assert g["k"] == 8 and not g["reliable"]
    for bet in (False, True):
        p = groups.plan([g], 0.03, Z, bet=bet)["groups"][0]
        assert p["more"] >= 23                              # at least a tenth more, and a floor or betting route
    floor = groups.plan([g], 0.03, Z, bet=False)["groups"][0]
    p_hat = g["est"]["theta"] if g["est"] else 8 / 229
    assert floor["need"] >= 229 + math.ceil(2 / min(p_hat, 1 - p_hat)) or floor["kind"] == "exact"


def test_disagreements_come_from_the_sums_and_only_without_weights():
    rng = np.random.default_rng(5)
    f, y, lab = _sample(rng, 400, 0.4, 0.9, 120)
    s = _group("g", f, y, lab)
    assert groups.disagreements(s) == int((f != y)[lab].sum())
    w = groups.sums("g", rng.uniform(1, 3, 400), f, y, lab, lab)
    assert groups.disagreements(w) is None


def test_a_group_short_of_disagreements_gets_betting_and_a_plan_for_more(monkeypatch):
    """#52: a group with 60 labels each way but few disagreements is reliable with no disagreement floor, and not with
    a floor of 10; its plan then asks for more labels or takes the betting route."""
    from pgdocket import estimate
    N = 2000
    y = np.r_[np.ones(1000, int), np.zeros(1000, int)]
    f = y.copy()
    f[np.arange(0, 2000, 50)] ^= 1                                     # 2 % wrong, both ways
    lab = np.zeros(N, bool)
    lab[np.r_[np.arange(0, 1000, 17), np.arange(1001, 2000, 17)][:120]] = True
    monkeypatch.setattr(estimate, "MIN_DISAGREE", 0)                   # before #52
    g = groups.summarise([_group("g", f, y, lab)], Z)[0]
    d = int((f != y)[lab].sum())
    assert g["disagree"] == d and d < 10 and min(g["k"], g["n"] - g["k"]) >= 10 and g["reliable"]
    monkeypatch.setattr(estimate, "MIN_DISAGREE", 10)
    g = groups.summarise([_group("g", f, y, lab)], Z)[0]
    assert not g["reliable"]
    p = groups.plan([g], 0.02, Z, bet=False)["groups"][0]
    assert p["need"] >= g["n"] + math.ceil((10 - d) / ((d + 0.5) / (g["n"] + 1))) or p["kind"] == "exact"
