"""Labels drawn within the top band of a yes/no decision's scores (#53): the band, how a CSV row records it, and the
threshold `calibration.fit` takes from it."""
import numpy as np

from pgdocket import band, calibration
from pgdocket import metrics as M

SPEC = {"kind": "noul", "question": "q"}


def test_the_band_is_the_rows_answered_yes_and_at_least_n():
    scores = [0.95] * 30 + [0.6] * 20 + list(np.linspace(0.0, 0.45, 950))
    assert band.cut(scores, 40) == 0.6                         # 50 rows answered yes: K = 50
    assert band.cut(scores, 100) == sorted(scores, reverse=True)[99]
    assert band.cut([0.2, 0.7], 5) == 0.2                      # at most every row
    assert band.cut([], 5) is None


def test_a_csv_row_says_which_band_it_was_drawn_in():
    text = band.drawn(3, 0.8731)
    assert band.parse(text) == (3, 0.8731) and band.parse(" " + text + " ") == (3, 0.8731)
    assert band.parse("at random") is None and band.parse("by weight") is None and band.parse("") is None


def _rare(rng, n_rows=4000):
    """An answer on 4 % of rows that the model scores high, and a few high-scored mistakes."""
    y = np.zeros(n_rows, bool)
    y[rng.choice(n_rows, 160, replace=False)] = True
    p = np.where(y, rng.uniform(0.9, 0.99, n_rows), rng.uniform(0.0, 0.5, n_rows))
    p[rng.choice(np.flatnonzero(~y), 3, replace=False)] = 0.95
    return p, y


def test_fit_takes_the_threshold_from_the_band_and_the_rest_from_random_labels():
    rng = np.random.default_rng(53)
    p, y = _rare(rng)
    rand = rng.choice(len(p), 200, replace=False)
    answers = [{"noul": float(x)} for x in p[rand]]
    cal = calibration.fit(SPEC, answers, list(y[rand]), 0.9, 0.05)
    assert cal["threshold"] is None and "threshold_from" not in cal        # 200 at random: none (#51)
    c = band.cut(p, 200)
    inside = np.flatnonzero(p >= c)
    b = {"cut": c, "answers": [{"noul": float(x)} for x in p[inside]], "labels": list(y[inside])}
    with_band = calibration.fit(SPEC, answers, list(y[rand]), 0.9, 0.05, band=b)
    assert with_band["threshold_from"] == "band" and with_band["band"]["labels"] == len(inside)
    t = with_band["threshold"]
    assert t is not None and t >= c
    acc = p >= t
    assert y[acc].mean() >= 0.9                                            # it holds on the rows it accepts
    th = M.precision_threshold(p[inside], y[inside].astype(float), 0.9, 0.05)["chosen"]
    assert t == th["threshold"]
    assert (with_band["a"], with_band["b"]) == (cal["a"], cal["b"])       # the Platt map from random labels only
