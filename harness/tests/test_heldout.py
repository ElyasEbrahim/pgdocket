"""#57: the held-out study reproduces the check's cut on all 500 labels and measures halves that don't overlap."""
import json
import os

import numpy as np

from jevbench import heldout
from pgdocket import metrics as M

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def test_load_reproduces_the_reported_cut():
    score, correct, positives, cfg = heldout.load(os.path.join(ROOT, "results", "check-k8s-sig"))
    assert len(score) == 500 and positives is None
    c = M.precision_threshold(score, correct, 0.9, 0.05)["chosen"]
    assert round(c["threshold"], 3) == 0.769 and c["accepted"] == 450       # as the report says


def test_yes_no_check_loads_positives():
    score, correct, positives, cfg = heldout.load(os.path.join(ROOT, "results", "check-k8s-feature"))
    assert cfg.kind == "noul" and np.array_equal(correct, positives)


def test_split_applies_the_first_half_cut_to_the_second():
    rng = np.random.default_rng(0)
    score = rng.uniform(size=400)
    correct = (rng.uniform(size=400) < 0.5 + 0.5 * score).astype(float)     # right more often at high scores
    rows = heldout.split_study(score, correct, None, 0.8, splits=20, seed=1)
    got = [r for r in rows if r]
    assert got
    for r in got:
        assert r["fit"]["n"] >= 58                                           # calibrate's start
        assert 0 < r["held"]["share"] <= 1
    s = heldout.summarise(rows, 0.8)
    assert s["certified"] == len(got) / 20 and s["precision_pooled"] is not None


def test_no_threshold_is_reported_as_uncertified():
    score = np.linspace(0, 1, 200)
    correct = np.zeros(200)                                                  # never right: nothing certifies
    s = heldout.summarise(heldout.split_study(score, correct, None, 0.9, splits=5), 0.9)
    assert s["certified"] == 0 and "share_median" not in s


def test_the_demo_check_held_out_in_a_sentence(tmp_path):
    out = heldout.run(results=os.path.join(ROOT, "results"), out=str(tmp_path), splits=20, checks=("demo/check",),
                      targets=(0.9,), title="Held-out auto rate")
    with open(os.path.join(out, "summary.json")) as f:
        entry = json.load(f)["checks"]["demo/check"]
    assert entry["targets"]["0.9"]["all_500"]["share"] == 0.902                # step A1's in-sample figure
    line = heldout.sentence("demo/check", entry, 0.9)
    assert "accepts 90.2 % (92.5 % right)" in line and "Fitted on 250 labels and measured on the other 250" in line
    with open(os.path.join(out, "report.md")) as f:
        assert f.readline() == "# Held-out auto rate\n"


def test_a_sentence_says_when_nothing_is_certified():
    entry = {"n": 200, "targets": {"0.9": {"all_500": None, "held_out": {"splits": 5, "certified": 0.0}}}}
    assert heldout.sentence("x", entry, 0.9).endswith("no cut is certified in any of 5 splits.")
