"""`jevbench imperfect` (#56): the pairs, the prediction-powered bound with a free label in the model's place, its fixed
sequence, and counts as `estimate` gives them. No downloaded data is needed."""
import numpy as np
import pytest

from jevbench import decidesql as DS
from jevbench import imperfect as I


def _cell(ref, ids, p, y):
    return {"domain": "d", "atom": "a", "decider": "m", "family": "f", "ref": ref, "ids": list(ids),
            "p": np.asarray(p, float), "y": np.asarray(y, int)}


def test_pairs_align_the_two_references_on_shared_items():
    data = _cell("data", [1, 2, 3, 4], [0.9, 0.8, 0.7, 0.6], [1, 1, 0, 0])
    text = _cell("text", [2, 3, 4, 5], [0.8, 0.7, 0.6, 0.5], [1, 0, 1, 0])
    (pair,) = I.pairs([data, text])
    assert pair["p"].tolist() == [0.8, 0.7, 0.6] and pair["data"].tolist() == [1, 0, 0] and pair["text"].tolist() == [1, 0, 1]
    text["p"] = np.array([0.8, 0.71, 0.6, 0.5])
    with pytest.raises(ValueError, match="disagree on the model's scores"):
        I.pairs([data, text])


def _scene(n=6000, flip=0.0, seed=0):
    rng = np.random.default_rng(seed)
    p = rng.random(n)
    careful = (rng.random(n) < np.clip(1.4 * p - 0.2, 0, 1)).astype(int)       # precise at the top
    free = np.where(rng.random(n) < flip, 1 - careful, careful)
    return p, careful, free, rng


def test_the_bound_is_a_lower_bound_and_exact_with_every_row_labelled():
    """A one-sided 95 % bound: over draws it exceeds the true share at most about 5 % of the time, whatever the proxy.
    (#56 found that with labels mostly yes, the bound is set by betting's first run of yeses, where λ is still 0, so the
    proxy may not tighten it: what the study measures.)"""
    p, careful, _, rng = _scene()
    t = float(np.quantile(p, 0.7))                                             # the top 30 %
    true = careful[p >= t].mean()
    for free in (careful, rng.integers(0, 2, len(p)), np.where(rng.random(len(p)) < 0.2, 1 - careful, careful)):
        over = sum(I.pp_lower(p, careful, free, np.random.default_rng([4, i]).choice(len(p), 200, replace=False), t)
                   > true + 1e-12 for i in range(200))
        assert over <= 20                                                      # 5 % of 200, with room for chance
    top = np.flatnonzero(p >= t)
    every = np.concatenate([top, np.flatnonzero(p < t)])                      # every row at or above t labelled
    assert I.pp_lower(p, careful, careful, every, t) == true


def test_the_fixed_sequence_certifies_validly_with_a_noisy_proxy():
    p, careful, free, rng = _scene(flip=0.1, seed=3)
    for i in range(5):
        idx = np.random.default_rng([3, i]).choice(len(p), 200, replace=False)
        t = I.pp_threshold(p, careful, free, idx)
        if t is not None:
            assert careful[p >= t].mean() >= 0.9


def test_counts_with_the_models_answers_are_estimate_s():
    p, careful, _, rng = _scene(n=3000, seed=5)
    idx = rng.choice(len(p), 200, replace=False)
    assert I.count_with((p >= 0.5).astype(float), careful, idx) == DS.pg_count(p, careful, idx)


def test_one_draw_scores_every_arm():
    p, careful, free, rng = _scene(n=3000, flip=0.05, seed=7)
    pair = {"domain": "d", "atom": "a", "decider": "m", "family": "f", "p": p, "text": careful, "data": free}
    out = I.draw(pair, "text", DS.Population(p, careful), np.random.default_rng(1), counts=True)
    assert set(out["t"]) == set(I.ARMS) and set(out["c"]) == {"P", "F", "PP"}
    row = I.run_pair(pair, "text", "selection", draws=3)
    assert row["draws"] == 3 and row["counts"] and 0 < row["agree"] < 1
