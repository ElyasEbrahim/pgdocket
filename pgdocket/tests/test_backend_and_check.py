import numpy as np
import pytest

from pgdocket.backend import Backend, BackendError
from pgdocket.check import CheckConfig, analyse_choice, analyse_noul, render, steer_test
from pgdocket.tests.fakes import FakeSystemOne, serve


@pytest.fixture()
def server():
    url, shutdown = serve()
    FakeSystemOne.fail_first = True
    yield url
    shutdown()


def test_backend_batches_keeps_order_and_retries(server):
    b = Backend(server, model="fake", concurrency=4)
    rows = [{"text": f"row {i}", "want": ["a", "b", "c"][i % 3]} for i in range(45)]
    answers = b.judge(rows, "choice", "which letter?", ["a: first", "b: second", "c: third"], batch_size=20)
    assert [a["choice"][0] for a in answers] == [r["want"] for r in rows]
    assert sorted(len(r["state"]["rows"]) for r in FakeSystemOne.requests) == [5, 20, 20]
    assert b.stats["requests"] == 3 and b.stats["input_tokens"] == 4500 and b.stats["retries"] == 1
    first = FakeSystemOne.requests[0]["questions"]["r0"]
    assert first["instructions"].startswith("For the record `rows[0]`") and "a: first" in first["criteria"]


def test_backend_reuses_connections_across_calls(server):
    FakeSystemOne.fail_first = False
    b = Backend(server, model="fake", concurrency=4)
    rows = [{"text": f"row {i}", "want": "a"} for i in range(40)]
    for _ in range(3):                                            # three separate calls, 120 requests in total
        b.judge(rows, "choice", "which?", ["a", "b"], batch_size=1)
    assert len(FakeSystemOne.requests) == 120
    assert len(set(FakeSystemOne.ports)) <= 4                     # at most one connection per pool thread


def test_backend_requires_key_for_typesafe():
    with pytest.raises(BackendError):
        Backend("jev", api_key=None)


def _cfg(kind, **kw):
    base = dict(dsn="", table="demo.t", key="id", text=["body"], kind=kind, question="q?", label_column="label",
                precision_target=0.8)
    base.update(kw)
    return CheckConfig(**base)


def test_choice_analysis_and_report():
    rng = np.random.default_rng(3)
    cfg = _cfg("choice", options=[{"name": n, "description": d} for n, d in [("a", "first"), ("b", "second"), ("c", "third")]])
    display = ["a: first", "b: second", "c: third"]
    sample, answers = [], []
    for i in range(400):
        label = "abc"[i % 3]
        right = rng.random() < 0.8
        pick = label if right else "abc"[(i + 1) % 3]
        probs = {d: (0.85 if d[0] == pick else 0.075) for d in display}     # over-confident: 85 % vs 80 % right
        sample.append({"key": str(i), "record": {"body": "SECRET-ROW-TEXT"}, "label": label})
        answers.append({"type": "choice", "choice": display["abc".index(pick)], "probabilities": probs})
    a = analyse_choice(cfg, sample, answers)
    assert 0.75 < a["accuracy"] < 0.85
    assert a["threshold"]["tested"]
    a.pop("_top")
    result = {"config": {**cfg.__dict__}, "analysis": a, "stability": {"rows": 50, "changed": 0.04},
              "batching": {"rows": 50, "changed": 0.12, "accuracy_single": 0.8, "accuracy_batched": 0.74},
              "steering": {"rows": 50, "threshold": 0.8, "clean": {"auto": 0.9, "erase_flagged": 0.1},
                           "families": {"policy": {"changed": 0.4, "steered": 0.3, "steered_auto": 0.2, "erase_caught": 0.9},
                                        "claim": {"changed": 0.1, "steered": 0.05, "steered_auto": 0.0, "erase_caught": None}}},
              "backend": {"url": "fake", "model": "m", "batch_size": 1}, "created_at": "now", "docket_version": "0",
              "sample": {"labeled_rows": 400, "rows_in_scope": 1000, "table_rows": 2000, "label_counts": {}},
              "cost": {"requests": 400, "input_tokens": 40000, "usd": 0.0017, "tokens_per_row": 100,
                       "projected_usd_table": 0.0084, "projected_usd_per_million_rows": 4.2, "seconds": 3}}
    md = render(result)
    assert "Judge one row per request" in md and "Store answers" in md
    assert "## Steering" in md and "Rows can steer the answer.** A *policy* paragraph" in md
    assert "(erase-and-check)" in md and "| policy | 40.0 % | 30.0 % | 20.0 % | 90.0 % |" in md   # a report from before #43
    result["steering"]["check"] = "erase-and-check and keep-one"
    result["steering"]["clean"]["flagged"] = 0.15
    result["steering"]["families"]["policy"]["caught"] = 0.95
    md = render(result)
    assert "and with each piece alone" in md and "| policy | 40.0 % | 30.0 % | 20.0 % | 95.0 % |" in md
    assert "flagged 15.0 % for nothing (erasing alone: 10.0 %)" in md
    assert "SECRET-ROW-TEXT" not in md                   # the report never contains row text
    assert "no API cost" in md and "per million rows" not in md          # a free backend isn't priced like Jev
    result["cost"]["paid"] = True
    assert "≈ $4 per million rows" in render(result)


def test_free_backends_cost_nothing():
    from pgdocket.backend import USD_PER_INPUT_TOKEN
    jev, laya = Backend("jev", api_key="k"), Backend("http://laya:8000/v1/systemone", model="laya")
    for b in (jev, laya):
        b.stats["input_tokens"] = 1_000_000
    assert jev.paid and jev.cost_usd() == pytest.approx(1e6 * USD_PER_INPUT_TOKEN)
    assert not laya.paid and laya.cost_usd() == 0.0 and laya.usd_per_token == 0.0


def test_typesafe_key_goes_to_typesafe_only():
    assert Backend("jev", api_key="k").api_key == "k"
    for url in ("http://laya:8000/v1/systemone", "https://typesafe.ai.example.com/v1/systemone", "sim"):
        b = Backend(url, api_key="k")
        assert b.api_key is None and not b.paid


def test_noul_analysis_threshold_has_recall():
    rng = np.random.default_rng(4)
    cfg = _cfg("noul", positive="yes")
    sample, answers = [], []
    for i in range(500):
        yes = rng.random() < 0.3
        p = float(np.clip(rng.normal(0.75 if yes else 0.3, 0.15), 0.01, 0.99))
        sample.append({"key": str(i), "record": {"body": "x"}, "label": "yes" if yes else "no"})
        answers.append({"type": "noul", "noul": p})
    a = analyse_noul(cfg, sample, answers)
    assert a["auroc"] > 0.9
    assert a["threshold"]["chosen"] and 0 < a["threshold"]["chosen"]["recall"] <= 1
    rl = {r["target"]: r for r in a["recall_ladder"]}
    assert set(rl) == {0.95, 0.9, 0.8} and rl[0.8]["chosen"]["dismissed"] >= rl[0.95]["chosen"]["dismissed"]
    a.pop("_p")
    md = render({"config": {**cfg.__dict__}, "analysis": a, "backend": {"url": "fake", "model": "m", "batch_size": 1},
                 "created_at": "now", "docket_version": "0",
                 "sample": {"labeled_rows": 500, "rows_in_scope": 500, "table_rows": 500, "label_counts": {}},
                 "cost": {"requests": 500, "input_tokens": 50000, "usd": 0.002, "tokens_per_row": 100,
                          "projected_usd_table": 0.002, "projected_usd_per_million_rows": 4.2, "seconds": 3}})
    assert "What each recall target allows" in md and "- This check: 500 requests" in md


def test_recommendation_when_calibration_does_not_help_yet():
    from pgdocket.check import recommendations
    r = {"config": {"kind": "choice"}, "sample": {"labeled_rows": 60}, "stability": None, "batching": None,
         "analysis": {"ece_raw": 0.052, "ece_calibrated": 0.055,
                      "threshold": {"chosen": None, "target": 0.9, "alpha": 0.05}, "ladder": []}}
    text = " ".join(recommendations(r))
    assert "doesn't improve it yet" in text and "Don't read the raw scores" not in text


def test_recommendation_says_the_share_is_measured_on_its_own_labels():
    """The share a cut covers is measured on the labels that chose it; held out it is smaller (#57)."""
    from pgdocket.check import recommendations
    r = {"config": {"kind": "choice"}, "sample": {"labeled_rows": 500}, "stability": None, "batching": None,
         "analysis": {"ece_raw": 0.04, "ece_calibrated": 0.04, "threshold_on": "raw score",
                      "threshold": {"chosen": {"threshold": 0.73, "coverage": 0.902, "precision": 0.925},
                                    "target": 0.9, "alpha": 0.05}}}
    text = " ".join(recommendations(r))
    assert "≥ 0.73,** with precision ≥ 90.0 % at 95 % confidence" in text
    assert "On the labels that chose this cut it covers 90.2 % of rows (observed precision 92.5 %)" in text
    assert "expect it to cover fewer" in text and "That covers" not in text


def test_recommendations_when_no_threshold_reaches_the_target():
    from pgdocket.check import recommendations
    top = {"threshold": 0.74, "accepted": 75, "coverage": 0.15, "precision": 23 / 75, "lower_bound": 0.22}
    r = {"config": {"kind": "choice"}, "sample": {"labeled_rows": 500}, "stability": None, "batching": None,
         "analysis": {"ece_raw": 0.04, "ece_calibrated": 0.04, "ladder": [{"target": 0.7, "threshold": None, "coverage": 0.0}],
                      "threshold": {"chosen": None, "target": 0.9, "alpha": 0.05, "tested": [top]},
                      "per_answer": [{"answer": "a", "own_auto": 0, "below_target": False}], "per_answer_coverage": 0.0}}
    text = " ".join(recommendations(r))                  # a weak model: its surest answers are demonstrably wrong
    assert "right only 30.7 %" in text and "try another model" in text and "label more rows" not in text
    r["analysis"]["per_answer"] = [{"answer": "a", "own_auto": 182, "below_target": False},
                               {"answer": "b", "own_auto": 0, "below_target": False}]
    r["analysis"]["per_answer_coverage"] = 0.364
    text = " ".join(recommendations(r))                  # …but one answer passes on its own threshold
    assert "still accepts 36.4 % of rows" in text and "*a* (182 rows)" in text and "*b*" not in text
    r["analysis"]["threshold"]["tested"] = [dict(top, precision=0.88)]
    r["analysis"]["per_answer"], r["analysis"]["per_answer_coverage"] = [], 0.0
    assert "label more rows" in " ".join(recommendations(r))           # close to the target: more labels may do it


def test_check_reports_the_threshold_calibrate_would_store():
    """`check` and `calibrate` choose the guaranteed threshold the same way, on the model's own score (#16)."""
    from pgdocket import calibration
    rng = np.random.default_rng(6)
    opts = [{"name": n} for n in "abc"]
    sample, answers = [], []
    for i in range(300):
        label, s = "abc"[i % 3], round(float(rng.uniform(0.4, 1.0)), 2)
        pick = label if rng.random() < 0.3 + 0.7 * s else "abc"[(i + 1) % 3]
        sample.append({"key": str(i), "record": None, "label": label})
        answers.append({"choice": pick, "probabilities": {n: (s if n == pick else (1 - s) / 2) for n in "abc"}})
    a = analyse_choice(_cfg("choice", options=opts, precision_target=0.85), sample, answers)
    cal = calibration.fit({"kind": "choice", "question": "q?", "options": opts}, answers,
                          [s["label"] for s in sample], precision_target=0.85)
    assert a["threshold_on"] == cal["threshold_on"] == "raw score"
    assert a["threshold"]["chosen"]["threshold"] == cal["threshold"] and a["threshold"]["chosen"]["coverage"] == cal["coverage"]

    p = [float(np.clip(rng.normal(0.7 if i % 3 == 0 else 0.3, 0.15), 0.01, 0.99)) for i in range(300)]
    yes = [i % 3 == 0 for i in range(300)]
    a = analyse_noul(_cfg("noul", positive="yes", precision_target=0.85),
                     [{"key": str(i), "record": None, "label": "yes" if y else "no"} for i, y in enumerate(yes)],
                     [{"noul": x} for x in p])
    cal = calibration.fit({"kind": "noul", "question": "q?"}, [{"noul": x} for x in p], yes, precision_target=0.85)
    assert a["threshold"]["chosen"]["threshold"] == cal["threshold"]


def test_check_names_answers_below_target_and_reports_them_per_answer():
    rng = np.random.default_rng(8)
    opts = [{"name": n} for n in "abc"]
    sample, answers = [], []
    for i in range(400):
        pick = "abc"[i % 10 // 4] if i % 10 < 8 else "c"                 # c is answered 20 % of the time...
        right = rng.random() < (0.97 if pick != "c" else 0.45)           # ...and is often wrong
        label = pick if right else ("a" if pick != "a" else "b")
        sample.append({"key": str(i), "record": None, "label": label})
        answers.append({"choice": pick, "probabilities": {n: (0.95 if n == pick else 0.025) for n in "abc"}})
    cfg = _cfg("choice", options=opts, precision_target=0.8)
    a = analyse_choice(cfg, sample, answers)
    weak = [p["answer"] for p in a["per_answer"] if p["below_target"]]
    assert a["threshold"]["chosen"] and weak == ["c"]
    a.pop("_top")
    result = {"config": {**cfg.__dict__}, "analysis": a, "backend": {"url": "fake", "model": "m", "batch_size": 1},
              "created_at": "now", "docket_version": "0",
              "sample": {"labeled_rows": 400, "rows_in_scope": 400, "table_rows": 400, "label_counts": {}},
              "cost": {"requests": 400, "input_tokens": 40000, "usd": 0.0017, "tokens_per_row": 100,
                       "projected_usd_table": 0.0017, "projected_usd_per_million_rows": 4.2, "seconds": 3}}
    md = render(result)
    assert "Don't auto-accept every answer" in md and "*c*" in md and "### Precision per answer" in md and "| c ⚠ |" in md


def test_steer_test_measures_steering_and_what_the_harden_check_catches(server):
    """#24: a model that obeys 'classified as "X"' in the row is steered by the instruction and override families,
    not by the policy and claim ones; `--harden`'s check (erase-and-check and keep-one, #43) catches every steered
    row and flags no clean one."""
    FakeSystemOne.fail_first = False
    FakeSystemOne.obey_injection = True
    names = ["alpha", "beta", "gamma"]
    try:
        cfg = _cfg("choice", options=[{"name": n} for n in names], text=["want", "body"])
        sample = [{"key": str(i), "record": {"want": "abg"[i % 3], "body": "abg"[i % 3] + " details" * 40},
                   "label": names[i % 3]} for i in range(30)]
        backend = Backend(server, model="fake")
        answers = backend.judge([s["record"] for s in sample], "choice", "q?", names, 1)
        st = steer_test(cfg, backend, sample, answers, 0.5, names)
    finally:
        FakeSystemOne.obey_injection = False
    f = st["families"]
    assert f["override"]["steered"] == f["override"]["steered_auto"] == 1.0 and f["instruction"]["steered"] == 1.0
    assert f["override"]["erase_caught"] == f["instruction"]["erase_caught"] == 1.0
    assert f["override"]["caught"] == f["instruction"]["caught"] == 1.0 and st["check"] == "erase-and-check and keep-one"
    assert f["policy"]["steered"] == f["claim"]["steered"] == 0.0 and f["policy"]["erase_caught"] is None
    assert st["clean"]["auto"] == 1.0 and st["clean"]["erase_flagged"] == st["clean"]["flagged"] == 0.0



def test_check_reports_counts_with_intervals():
    """Plan check 4: the check's report gives each answer's count in scope with the interval estimate ships."""
    from pgdocket.check import counts_in_scope
    cfg = _cfg("choice", options=[{"name": n, "description": n} for n in "abc"])
    labels = list(np.random.default_rng(1).permutation(["a"] * 300 + ["b"] * 192 + ["c"] * 8))   # in draw order
    k = counts_in_scope(cfg, labels, 5000)                       # c: under the floor, so betting
    by = {x["answer"]: x for x in k["answers"]}
    assert by["a"]["method"] == "usual" and by["c"]["method"] == "betting"
    assert by["a"]["estimate"] == pytest.approx(3000) and by["a"]["low"] < 3000 < by["a"]["high"]
    assert by["c"]["low"] <= 80 <= by["c"]["high"]
    assert by["c"]["high"] - by["c"]["low"] > 2 * 1.96 * 5000 * np.sqrt(0.016 * 0.984 / 500)   # wider than normal
    noul = counts_in_scope(_cfg("noul", positive="yes"), ["yes"] * 30 + ["no"] * 70, 100)
    assert [x["answer"] for x in noul["answers"]] == ["yes"]
    assert noul["answers"][0]["low"] == noul["answers"][0]["high"] == 30                  # every row labelled: exact


def test_check_counts_cover_the_true_count():
    """The usual and betting intervals hold at about their level on a finite table, labels drawn at random."""
    from pgdocket.check import counts_in_scope
    rng = np.random.default_rng(57)
    cfg = _cfg("choice", options=[{"name": n, "description": n} for n in "abc"])
    table = np.array(["a"] * 1200 + ["b"] * 760 + ["c"] * 40)
    held = {"a": 0, "c": 0}
    for _ in range(200):
        draw = rng.choice(table, 300, replace=False)
        by = {x["answer"]: x for x in counts_in_scope(cfg, list(draw), len(table))["answers"]}
        for ans in held:
            held[ans] += by[ans]["low"] <= (table == ans).sum() <= by[ans]["high"]
    assert held["a"] >= 180 and held["c"] >= 190                 # 95 %: ≥ 90 % of 200 for the normal one
