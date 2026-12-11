"""#58: the fair replay repeats #51's pg and ds draws exactly, and gives DecideSQL pg's labels in the third arm."""
import gzip
import os

import numpy as np

from jevbench import decidejev as J
from jevbench import decidesql as D
from jevbench import fairreplay as F


def _cell(n=1500, prevalence=0.3, seed=0):
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < prevalence).astype(int)
    p = np.clip(np.where(y == 1, rng.normal(0.75, 0.15, n), rng.normal(0.3, 0.15, n)), 0.001, 0.999)
    return {"domain": "movies", "atom": "positive", "decider": "test", "family": "test", "ref": "data", "p": p, "y": y}


def test_pg_and_ds_repeat_51s_draws():
    cell = _cell()
    old, new = D.run_cell(cell, draws=8), F.run_cell(cell, draws=8)
    for arm in ("pg", "ds"):
        for k in ("acc_claims", "acc_miss", "acc_rows", "dis_claims", "dis_miss", "dis_rows", "covered", "none"):
            assert new[f"{arm}_{k}"] == old[f"{arm}_{k}"], (arm, k)


def test_same_labels_arm_uses_the_random_labels_unweighted():
    cell = _cell(seed=1)
    p, y = cell["p"], cell["y"]
    idx = np.random.default_rng(3).choice(len(p), size=200, replace=False)
    out = F.ds_same_draw(p, y, idx)
    a, b = D.ds_platt(p[idx], y[idx])
    q = D.ds_sigmoid(a * D.ds_logit(p) + b)
    assert out["acc"] == D.expected_precision_set(q, y)[0]
    assert abs((out["lo"] + out["hi"]) / 2 - q.sum()) < 1e-6


def test_scope_and_verdict_on_a_clean_cell():
    rows = [F.run_cell(_cell(seed=s), draws=20) for s in range(3)]
    for r in rows:
        r["decider"] = F.JEV
    v = F.verdict(rows)
    assert set(v["holds"]) == {"precision", "recall", "counts"}
    s = F.scope(rows, "ds_same")
    assert 0 <= s["accept_rows"]["share"] <= 1 and s["cells"] == 3


def test_jev_answers_round_trip(tmp_path):
    for domain in D.DOMAINS:
        with gzip.open(os.path.join(tmp_path, f"{domain}.csv.gz"), "wt") as f:
            f.write("item_id,atom,p\n7,positive,0.81\n8,positive,\n")
    got = J.load(str(tmp_path))
    assert got[("movies", "positive")] == {7: 0.81}                       # a missing answer is left out


class _Fake:
    model = "m"

    def _post(self, body):
        return {"answers": {"q0": {"noul": 0.9}, "q1": {}}, "usage": {"input_tokens": 12}}


def test_ask_packs_questions_and_reads_missing_answers():
    ps, tokens = J._ask(_Fake(), "a text", ["first?", "second?"])
    assert ps == [0.9, None] and tokens == 12
