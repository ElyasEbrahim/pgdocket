"""`jevbench disagreefloor` (#52): the intervals `docket.estimate()` gives under each floor, and the rule fixed in the
issue. No downloaded data is needed."""
import math

import numpy as np

from jevbench import decidesql as DS
from jevbench import disagreefloor as F


def test_reported_follows_docket_estimate():
    normal, bet = (10.0, 20.0), (8.0, 22.0)
    assert F.reported(0, True, 3, normal, bet) == (normal, "normal")
    assert F.reported(5, True, 3, normal, bet) == (bet, "betting")        # short of disagreements
    assert F.reported(0, False, 30, normal, bet) == (bet, "betting")      # short of the first floor
    assert F.reported(5, True, 3, normal, None) == (normal, "flagged")    # betting rejects every share
    assert F.reported(5, True, 3, None, None) == (None, "none")


def test_the_current_floor_is_the_interval_pg_count_gives():
    rng = np.random.default_rng(3)
    y = (rng.random(3000) < 0.3).astype(float)
    p = np.clip(np.where(y == 1, 0.8, 0.2) + rng.normal(0, 0.25, 3000), 0, 1)
    f = (p >= 0.5).astype(float)
    for i in range(5):
        idx = np.random.default_rng([11, i, 0]).choice(3000, size=200, replace=False)
        each, d, normal, bet = F.one_draw(y, f, idx)
        lo, hi, method = DS.pg_count(p, y.astype(int), idx)
        ci, how = F.reported(F.E.MIN_DISAGREE, each, d, normal, bet)
        assert how.startswith(method[:6]) and math.isclose(ci[0], lo) and math.isclose(ci[1], hi)


def test_lower_tail_is_exact():
    assert math.isclose(F.lower_tail(455, 500, 0.95), DS.lower_tail(455, 500, 0.95), rel_tol=1e-9)
    assert F.lower_tail(1900, 2000, 0.95) > 0.5


def _cell(s, name, covered, draws):
    return {"name": name, "set": s, "draws": draws,
            "floors": {D: {"covered": covered[D], "betting": 0, "half": 1.0, "with": draws} for D in F.CANDIDATES}}


def test_the_rule_builds_the_smallest_floor_valid_on_every_set():
    good = {D: 480 for D in F.CANDIDATES}
    sel = [_cell("selection", f"s{i}", good, 500) for i in range(268)]
    sel.append(_cell("selection", "bad", {0: 455, 5: 450, 10: 476, 15: 478, 20: 480, 30: 480}, 500))
    conf = [_cell("confirmation", f"c{i}", good, 500) for i in range(268)]
    conf.append(_cell("confirmation", "bad", {0: 455, 5: 452, 10: 450, 15: 477, 20: 480, 30: 480}, 500))
    own = [_cell("own", f"o{i}", {D: 1920 for D in F.CANDIDATES}, 2000) for i in range(152)]
    v = F.rule(sel + conf + own)
    assert not v["floors"][0]["valid"] and not v["floors"][5]["valid"]
    assert v["floors"][10]["sets"]["selection"]["valid"] and not v["floors"][10]["sets"]["confirmation"]["valid"]
    assert v["chosen"] == 15
    v = F.rule([_cell(c["set"], c["name"], {D: 455 for D in F.CANDIDATES}, 500) if c["name"] == "bad" else c
                for c in sel + conf + own])
    assert v["chosen"] is None                                            # no floor fixes it: examined, not built
