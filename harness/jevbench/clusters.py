"""Guarantees when a table grows by new clusters: vehicles, movies and products (#54, no API calls)

`calibrate` and `estimate` assume that the labelled rows are a random sample of the rows they are applied to. A label
drawn with `pgdocket label --sample N` stays `random` for good, though, and tables grow. When the new rows come from
new clusters (a new customer's tickets, a new product's reviews), the old labels are a random sample of the old
clusters only, and rows in one cluster share answers and errors.

One draw, with no model calls:
1. A cell's clusters arrive in random order. The table at labelling time holds the first clusters, up to and
   including the one that brings it to a quarter of the cell's rows.
2. 200 labels at random from that table's rows, as `pgdocket label --sample 200` draws them.
3. The table grows to every row of the cell. Each arm's thresholds and count come from those labels, and the view
   applies the thresholds to the grown table.

Arms (the clusters are the vehicle, the movie and the product):
- PG: pgdocket as today: `calibration.fit` at 90 % precision and recall with α = 0.05, and `estimate`.
- DE: the same fixed sequences, each Clopper–Pearson bound on an effective sample size (Korn and Graubard, 1998): the
  rows tested over the design effect from the cluster-robust variance, at most the rows tested, times
  (t at n − 1 df / t at G − 1 df)², both at 1 − α; a design effect of 1 when every row tested is right or wrong.
- CB: the same fixed sequences, each bound the 5th percentile of 800 cluster-bootstrap replicates, every cluster of the
  table at labelling time resampled with its labelled rows (TaskBoot, Gan et al., arXiv:2609.34320).
- CR: Cluster-Robust PPI++ (Broska and Howes, arXiv:2610.09601) for the count: their standard error, λ from the
  cluster sums clipped to [0, 1], a normal quantile; `estimate`'s floors and betting below them unchanged.

The rule, fixed in issue #54 before any decision was compared with a label by cluster:
1. Thresholds (precision and recall together) and counts are judged separately, on the grown table and on both sets
   (selection, confirmation), by #51's tests: misses average at most 5.0 % over the cells and no cell misses
   significantly more than 5 % (one-sided exact binomial test at 0.05 / 269); coverage averages at least 94 % and no
   cell is significantly below 95 %.
2. A part that fails: an arm for it is valid if it passes the same tests on both sets. The valid arm that keeps the
   most is built (rows accepted and dismissed on the grown table; the narrowest mean interval), if it keeps at least
   half of what PG accepts and dismisses, or its intervals average at most twice PG's width. Otherwise the part is
   examined, not built.
3. If PG passes both parts, nothing is built.

Reported, not part of the rule: every arm on the table at labelling time and on the new rows alone; other clusters
(the make, the state, the critic, the reviewer); growth from half the rows; growth in date order.

Cluster keys and dates come from ids and source fields only:
- Vehicles: the complaint's vehicle, the vehicle's make and the complaint's state; the date received.
- Movies: the review's movie and critic; the review's date.
- Products: the review's product and reviewer; the review's time. A text found under several products goes to the one
  that holds the most other items of the domain.
Only summaries are written.
"""
import csv
import datetime as dt
import io
import json
import math
import os
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pgdocket import betting, calibration
from pgdocket import estimate as E

from . import decidesql as DS

OUT = "results/clusters"
N_LABELS = 200
DRAWS = 500
TARGET, ALPHA = 0.90, 0.05
GROWTH = 0.25                 # the table at labelling time holds a quarter of the cell's rows
BOOT = 800                    # cluster-bootstrap replicates, as in TaskBoot's synthetic study
CELLS = 269                   # the Bonferroni divisor, fixed in the issue
GRID = 20                     # precision_threshold's candidates
MIN_ACCEPT = max(20, 2 * math.ceil(math.log(ALPHA) / math.log(TARGET)))   # 58, as precision_threshold computes it
NEED = math.ceil(math.log(ALPHA) / math.log(TARGET))     # 29: the labelled yes rows a recall target needs at least
T_ARMS = ("PG", "DE", "CB")
C_ARMS = ("PG", "CR")
SCOPES = ("grown", "table", "new")
PRIMARY = {"vehicles": "vehicle", "movies": "movie", "products": "product"}
OTHER = {"vehicles": ("make", "state"), "movies": ("critic",), "products": ("user",)}
SETS = ("selection", "confirmation")
# Seed streams: a draw's arrival order and labels come from default_rng([cell seed, draw, stream]), its bootstrap
# from stream + 1. Other clusterings take 80, 82, ... in the order of OTHER.
STREAM = {("primary", "selection"): 40, ("primary", "confirmation"): 50, ("half", "selection"): 60,
          ("date", "selection"): 70}
SETTINGS = {"primary": {"frac": GROWTH, "order": "clusters"}, "half": {"frac": 0.5, "order": "clusters"},
            "date": {"frac": GROWTH, "order": "date"}}


# ============================================================================== cluster keys


def _ordinal(v):
    """A date, datetime, ISO string or epoch number as a sortable float; missing is last."""
    if v is None or v == "":
        return math.inf
    if isinstance(v, dt.datetime):
        return v.timestamp() / 86400.0
    if isinstance(v, dt.date):
        return float(v.toordinal())
    if isinstance(v, str):
        try:
            return float(dt.date.fromisoformat(v[:10]).toordinal())
        except ValueError:
            return math.inf
    return float(v)


def vehicle_keys(root):
    comp = DS._table(f"{root}/data/vehicles/complaint.parquet", ["cid", "vid", "state", "received"]).to_pydict()
    veh = DS._table(f"{root}/data/vehicles/vehicle.parquet", ["vid", "make"]).to_pydict()
    make = dict(zip(veh["vid"], veh["make"]))
    cids = comp["cid"]
    return {"vehicle": dict(zip(cids, comp["vid"])),
            "make": {c: make.get(v, f"?{v}") for c, v in zip(cids, comp["vid"])},
            "state": {c: s if s else "?" for c, s in zip(cids, comp["state"])},
            "date": {c: _ordinal(d) for c, d in zip(cids, comp["received"])}}, {}


def movie_keys(root, data):
    """The rows DecideSQL's Movies builder keeps (`decidesql.movie_reviews`), matched by reviewId and text key."""
    items = DS._items(root, "movies")
    csv.field_size_limit(1 << 26)
    got = {}
    with zipfile.ZipFile(f"{data}/sources/movies/movie.zip") as z, z.open("rotten_tomatoes_movie_reviews.csv") as raw:
        for r in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline="")):
            text, verdict = r.get("reviewText") or "", r.get("scoreSentiment")
            if len(text) < 30 or verdict not in ("POSITIVE", "NEGATIVE"):
                continue
            try:
                rid = int(r["reviewId"])
            except (TypeError, ValueError):
                continue
            if rid in items and rid not in got:
                got[rid] = (text, r["id"], r["criticName"], r["creationDate"])
    ok = {i for i in items if i in got and DS.text_key(got[i][0]) == items[i]}
    keys = {"movie": {}, "critic": {}, "date": {}}
    for i in items:
        if i in ok:
            keys["movie"][i], keys["critic"][i], keys["date"][i] = got[i][1], got[i][2] or "?", _ordinal(got[i][3])
        else:
            keys["movie"][i] = keys["critic"][i] = f"?{i}"
            keys["date"][i] = math.inf
    return keys, {"items": len(items), "matched": len(ok)}


def product_keys(root, data):
    """Every line of the source that DecideSQL's Products builder keeps (a text of 30 or more characters, 1 to 5 stars),
    by text key. A key on one product gives the item that product; a key on several goes to the one holding the most
    items whose key names one product (ties: the smallest parent_asin). The reviewer and time come from the first
    line of that key on that product."""
    items = DS._items(root, "products")
    want = set(items.values())
    lines = {}
    with open(f"{data}/sources/products/electronics_head250k.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("rating") not in (1.0, 2.0, 3.0, 4.0, 5.0):
                continue
            k = DS.text_key(DS.product_text(r.get("title"), r.get("text")))
            if k in want and len(DS.product_text(r.get("title"), r.get("text"))) >= 30:
                lines.setdefault(k, []).append((r["parent_asin"], r["user_id"], r.get("timestamp")))
    single = {}
    for i, k in items.items():
        prods = {x[0] for x in lines.get(k, ())}
        if len(prods) == 1:
            single[i] = next(iter(prods))
    held = {}
    for a in single.values():
        held[a] = held.get(a, 0) + 1
    keys, notes = {"product": {}, "user": {}, "date": {}}, {"items": len(items), "no line": 0, "several products": 0}
    for i, k in items.items():
        cand = sorted({x[0] for x in lines.get(k, ())})
        if not cand:
            keys["product"][i] = keys["user"][i] = f"?{i}"
            keys["date"][i] = math.inf
            notes["no line"] += 1
            continue
        if len(cand) > 1:
            notes["several products"] += 1
        a = cand[0] if len(cand) == 1 else max(cand, key=lambda x: (held.get(x, 0), [-ord(ch) for ch in x]))
        first = next(x for x in lines[k] if x[0] == a)
        keys["product"][i], keys["user"][i], keys["date"][i] = a, first[1], _ordinal(first[2])
    return keys, notes


def keys(data=DS.DATA):
    root = f"{data}/repo"
    out, notes = {}, {}
    out["vehicles"], notes["vehicles"] = vehicle_keys(root)
    out["movies"], notes["movies"] = movie_keys(root, data)
    out["products"], notes["products"] = product_keys(root, data)
    return out, notes


def attach(cells, k):
    """Each cell's cluster codes (0..C-1 over its rows) for every clustering of its domain, and its rows' dates."""
    for c in cells:
        dom = k[c["domain"]]
        c["codes"] = {}
        for name in (PRIMARY[c["domain"]],) + OTHER[c["domain"]]:
            vals = [str(dom[name][i]) for i in c["ids"]]
            u, inv = np.unique(np.array(vals, dtype=object).astype(str), return_inverse=True)
            c["codes"][name] = (inv.astype(np.int64), len(u))
        c["date"] = np.array([dom["date"][i] for i in c["ids"]], float)
    return cells


# ============================================================================== numerics


def _lgamma(x):
    return np.array([math.lgamma(v) for v in np.ravel(x)], float).reshape(np.shape(x))


def _betacf(a, b, x, iters=1000):
    """The continued fraction of the incomplete beta function (Numerical Recipes' betacf), on arrays."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = np.ones_like(a)
    d = 1.0 - qab * x / qap
    d = 1.0 / np.where(np.abs(d) < tiny, tiny, d)
    h = d.copy()
    for m in range(1, iters + 1):
        m2 = 2.0 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 / np.where(np.abs(1.0 + aa * d) < tiny, tiny, 1.0 + aa * d)
        c = 1.0 + aa / c
        c = np.where(np.abs(c) < tiny, tiny, c)
        h = h * d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 / np.where(np.abs(1.0 + aa * d) < tiny, tiny, 1.0 + aa * d)
        c = 1.0 + aa / c
        c = np.where(np.abs(c) < tiny, tiny, c)
        de = d * c
        h = h * de
        if np.all(np.abs(de - 1.0) < 3e-15):
            break
    return h


def _betacf_scalar(a, b, x, iters=1000):
    """_betacf for one value, in plain floats: the recall tests ask for thousands of single values."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (tiny if abs(d) < tiny else d)
    h = d
    for m in range(1, iters + 1):
        m2 = 2.0 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (tiny if abs(d) < tiny else d)
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (tiny if abs(d) < tiny else d)
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        de = d * c
        h *= de
        if abs(de - 1.0) < 3e-15:
            break
    return h


def _betainc_scalar(a, b, x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lbt) * _betacf_scalar(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf_scalar(b, a, 1.0 - x) / b


def betainc(a, b, x):
    """The regularized incomplete beta function I_x(a, b), on arrays."""
    a, b, x = (np.atleast_1d(np.asarray(v, float)).copy() for v in np.broadcast_arrays(a, b, x))
    if a.size <= 4:
        return np.array([_betainc_scalar(float(u), float(v), float(w)) for u, v, w in zip(a, b, x)])
    out = np.where(x >= 1.0, 1.0, 0.0)
    inside = (x > 0.0) & (x < 1.0)
    if inside.any():
        ai, bi, xi = a[inside], b[inside], x[inside]
        lbt = _lgamma(ai + bi) - _lgamma(ai) - _lgamma(bi) + ai * np.log(xi) + bi * np.log1p(-xi)
        direct = xi < (ai + 1.0) / (ai + bi + 2.0)
        val = np.empty_like(xi)
        if direct.any():
            val[direct] = np.exp(lbt[direct]) * _betacf(ai[direct], bi[direct], xi[direct]) / ai[direct]
        if (~direct).any():
            r = ~direct
            val[r] = 1.0 - np.exp(lbt[r]) * _betacf(bi[r], ai[r], 1.0 - xi[r]) / bi[r]
        out[inside] = val
    return out


def t_cdf(t, df):
    """P(T ≤ t) for Student's t with df degrees of freedom, t ≥ 0, on arrays."""
    t, df = np.broadcast_arrays(np.asarray(t, float), np.asarray(df, float))
    return 1.0 - 0.5 * betainc(df / 2.0, 0.5, df / (df + t * t))


_T = {}


def t_table(q=1 - ALPHA, top=N_LABELS):
    """The q quantile of Student's t for df = 1..top (index df; index 0 unused), by bisection on all df at once."""
    if (q, top) not in _T:
        df = np.arange(1, top + 1, dtype=float)
        lo, hi = np.zeros_like(df), np.full_like(df, 1.0)
        while True:
            short = t_cdf(hi, df) < q
            if not short.any():
                break
            hi = np.where(short, hi * 2, hi)
        for _ in range(80):
            mid = (lo + hi) / 2
            below = t_cdf(mid, df) < q
            lo, hi = np.where(below, mid, lo), np.where(below, hi, mid)
        _T[(q, top)] = np.concatenate([[np.nan], (lo + hi) / 2])
    return _T[(q, top)]


# ============================================================================== the bounds


def kg_passes(groups):
    """For each candidate, (k_c, n_c): right and tested rows per cluster. True where Korn and Graubard's
    Clopper–Pearson lower bound at 1 − α is at least the target."""
    T = t_table()
    kd, nd, ok = [], [], []
    for k_c, n_c in groups:
        m = n_c > 0
        k_c, n_c = np.asarray(k_c, float)[m], np.asarray(n_c, float)[m]
        g, n, k = len(n_c), float(n_c.sum()), float(k_c.sum())
        if g < 2 or k <= 0:
            kd.append(1.0)
            nd.append(2.0)
            ok.append(False)
            continue
        p = k / n
        deff = 1.0
        if 0 < p < 1:
            v = g / (g - 1) * float(np.sum((k_c - p * n_c) ** 2)) / n ** 2
            deff = v / (p * (1 - p) / n)
        n_df = n / max(1.0, deff) * (T[int(n) - 1] / T[g - 1]) ** 2
        kd.append(p * n_df)
        nd.append(n_df)
        ok.append(True)
    kd, nd = np.array(kd), np.array(nd)
    return np.array(ok) & (betainc(kd, nd - kd + 1.0, TARGET) <= ALPHA)


def cb_passes(W, num, den):
    """num, den: clusters × candidates. True where the α quantile of the replicates' ratios is at least the target;
    a replicate with nothing to divide by counts as 0."""
    nb, db = W @ num, W @ den
    r = np.divide(nb, db, out=np.zeros_like(nb), where=db > 0)
    return np.quantile(r, ALPHA, axis=0) >= TARGET


def cp_passes(k, n):
    return n > 0 and k > 0 and DS.M.clopper_pearson_lower(int(k), int(n), ALPHA) >= TARGET


# ============================================================================== the fixed sequences


def precision_candidates(score):
    """precision_threshold's candidates in its order, skipping as it skips: (threshold, rows accepted)."""
    out, last = [], None
    for i in range(1, GRID + 1):
        t = float(np.quantile(score, 1 - i / GRID))
        if last is not None and t == last:
            continue
        acc = score >= t
        if int(acc.sum()) < MIN_ACCEPT:
            continue
        last = t
        out.append((t, acc))
    return out


def precision_by(cands, passes):
    """The threshold the fixed sequence chooses, given each candidate's test."""
    chosen = None
    for (t, _), ok in zip(cands, passes):
        if not ok:
            break
        chosen = t
    return chosen


def recall_by(score, pos, test):
    """recall_threshold's candidates (the distinct scores, lowest first) and stopping. `test(d)` tests the candidates
    below which the d lowest-scored labelled positives fall; they share one test."""
    n = int(pos.sum())
    if not n:
        return None
    ps = np.sort(score[pos])
    chosen, memo = None, {}
    for t in np.unique(score):
        d = int(np.searchsorted(ps, t, "left"))
        if d not in memo:
            memo[d] = test(d)
        if not memo[d]:
            break
        chosen = float(t)
    return chosen


def thresholds(arm, s, y, cl, C, W=None):
    """An arm's thresholds from labels: s scores, y labels (0/1), cl the labelled rows' cluster (0..C-1, the clusters
    of the table at labelling time). Returns {"threshold", "recall_threshold"} as the view reads them."""
    ok, pos = y.astype(float), y.astype(bool)
    cands = precision_candidates(s)
    if arm == "DE":
        groups = [(np.bincount(cl[a], weights=ok[a], minlength=C), np.bincount(cl[a], minlength=C)) for _, a in cands]
        t = precision_by(cands, kg_passes(groups) if groups else [])
    else:
        num = np.stack([np.bincount(cl[a], weights=ok[a], minlength=C) for _, a in cands], 1) if cands else None
        den = np.stack([np.bincount(cl[a], minlength=C).astype(float) for _, a in cands], 1) if cands else None
        t = precision_by(cands, cb_passes(W, num, den) if cands else [])
    order = np.argsort(s[pos], kind="stable")
    pcl = cl[pos][order]
    n_c = np.bincount(pcl, minlength=C).astype(float)

    def test(d):
        kept = n_c - np.bincount(pcl[:d], minlength=C)
        if arm == "DE":
            return bool(kg_passes([(kept, n_c)])[0])
        return bool(cb_passes(W, kept[:, None], n_c[:, None])[0])

    return {"threshold": t, "recall_threshold": recall_by(s, pos, test)}


# ============================================================================== counts


def cr_count(p, y, idx, codes, C):
    """`estimate`'s count with Cluster-Robust PPI++ in place of PPI++ above its floors (Broska and Howes): the
    estimate θ = ȳ_l − λ(f̄_l − f̄_u), with ε_g = Σ labelled (y − θ) and Z_g = Σ (ξ − (n/N)(1 − ξ))(f − f̄) per cluster,
    λ = Σ ε_g Z_g / Σ Z_g² (from θ at λ = 1, clipped to [0, 1]) and se = √Σ(ε_g − λ Z_g)² / n; a normal quantile.
    Below the floors, the betting interval, as `pg_count` gives it. Returns (low, high, method)."""
    rows = len(p)
    f = (np.asarray(p) >= 0.5).astype(float)
    lab = np.zeros(rows, bool)
    lab[idx] = True
    yl, fl = np.asarray(y)[idx].astype(float), f[idx]
    n, N, k = len(idx), rows - len(idx), int(yl.sum())
    lo = hi = method = None
    reliable = False
    if 0 < k < n:
        reliable = min(k, n - k) >= E.MIN_EACH_SIDE and E.disagreements(fl, yl) >= E.MIN_DISAGREE
        w = np.where(lab, 1.0, -n / N)
        zg = np.bincount(codes, weights=w * (f - f.mean()), minlength=C)
        gap = fl.mean() - f[~lab].mean()

        def eps(theta):
            return np.bincount(codes[idx], weights=yl - theta, minlength=C)

        s22 = float(np.sum(zg ** 2))
        lam = 0.0 if s22 <= 0 else min(1.0, max(0.0, float(np.sum(eps(yl.mean() - gap) * zg)) / s22))
        theta = yl.mean() - lam * gap
        se = math.sqrt(float(np.sum((eps(theta) - lam * zg) ** 2))) / n
        z = E.norm_ppf(1 - ALPHA / 2)
        lo, hi, method = max(0.0, theta - z * se) * rows, min(1.0, theta + z * se) * rows, "normal"
    if not reliable:
        ci = betting.interval(yl, fl, float(f.sum()), rows, alpha=ALPHA)
        if ci is not None:
            lo, hi, method = ci[0] * rows, ci[1] * rows, "betting"
    return lo, hi, method


# ============================================================================== one draw


def table_rows(cell, setting, codes, C, rng):
    """The rows of the table at labelling time, as a boolean mask over the cell's rows."""
    n, frac = len(cell["p"]), SETTINGS[setting]["frac"]
    if SETTINGS[setting]["order"] == "date":
        order = np.lexsort((rng.random(n), cell["date"]))
        mask = np.zeros(n, bool)
        mask[order[:math.ceil(frac * n)]] = True
        return mask
    order = rng.permutation(C)
    cum = np.cumsum(np.bincount(codes, minlength=C)[order])
    k = int(np.searchsorted(cum, frac * n - 1e-9, "left")) + 1
    first = np.zeros(C, bool)
    first[order[:k]] = True
    return first[codes]


def draw(cell, setting, clustering, pop, rng, rng_boot):
    """One draw: every arm's outcome on the grown table, the table at labelling time and the new rows."""
    p, y = cell["p"], cell["y"]
    codes, C = cell["codes"][clustering]
    split_codes, split_C = (cell["codes"][PRIMARY[cell["domain"]]] if SETTINGS[setting]["order"] == "date"
                            else (codes, C))
    table = table_rows(cell, setting, split_codes, split_C, rng)
    t_idx = np.flatnonzero(table)
    idx = rng.choice(t_idx, size=N_LABELS, replace=False)
    s, yl = p[idx], y[idx]
    clusters = np.unique(codes[t_idx])                    # the clusters of the table at labelling time
    cl = np.searchsorted(clusters, codes[idx])
    W = rng_boot.multinomial(len(clusters), np.full(len(clusters), 1.0 / len(clusters)), size=BOOT).astype(float)
    cals = {"PG": calibration.fit(DS.SPEC, [{"noul": float(x)} for x in s], [bool(v) for v in yl], TARGET, ALPHA,
                                  recall_target=TARGET)}
    for arm in ("DE", "CB"):
        cals[arm] = thresholds(arm, s, yl, cl, len(clusters), W)
    pops = {"grown": pop, "table": DS.Population(p[table], y[table]), "new": DS.Population(p[~table], y[~table])}
    out = {"t": {(a, sc): DS.view(cals[a], pops[sc]) + (pops[sc].yes,) for a in T_ARMS for sc in SCOPES}}
    t_pos = np.searchsorted(t_idx, idx)
    out["c"] = {("PG", "grown"): DS.pg_count(p, y, idx) + (pop.yes,),
                ("PG", "table"): DS.pg_count(p[table], y[table], t_pos) + (pops["table"].yes,),
                ("CR", "grown"): cr_count(p, y, idx, codes, C) + (pop.yes,)}
    out["claims"] = {a: (cals[a].get("threshold") is not None, cals[a].get("recall_threshold") is not None)
                     for a in T_ARMS}
    out["size"] = {sc: pops[sc].n for sc in SCOPES}
    out["positives"] = int(yl.sum())
    return out


def _zero():
    t = {f"{a}_{sc}_{k}": 0 for a in T_ARMS for sc in SCOPES
         for k in ("acc_claims", "acc_miss", "acc_rows", "dis_claims", "dis_miss", "dis_rows")}
    t.update({f"{a}_{sc}_{k}": 0 for a, sc in (("PG", "grown"), ("PG", "table"), ("CR", "grown"))
              for k in ("covered", "none", "width")})
    t.update({f"{a}_{sc}_methods": {} for a, sc in (("PG", "grown"), ("PG", "table"), ("CR", "grown"))})
    t.update({f"{sc}_size": 0 for sc in SCOPES})
    # added after a four-draw trial run (not part of the rule): recall thresholds claimed from fewer labelled yes rows
    # than Clopper–Pearson needs to prove the target, log(α) / log(target) = 29
    t.update({f"{a}_few_dis_claims": 0 for a in T_ARMS})
    return t


def run_cell(cell, setting="primary", set_name="selection", clustering=None, draws=DRAWS):
    """A cell's draws, summed: per arm and scope, claims, misses and rows on each side, and the counts' coverage."""
    DS._fast()
    t_table()
    clustering = clustering or PRIMARY[cell["domain"]]
    if clustering == PRIMARY[cell["domain"]]:
        stream = STREAM[(setting, set_name)]
    else:                                                 # another clustering
        stream = 80 + 2 * OTHER[cell["domain"]].index(clustering)
    p, y = cell["p"], cell["y"]
    pop, base = DS.Population(p, y), DS._seed(cell)
    tot = _zero()
    for i in range(draws):
        out = draw(cell, setting, clustering, pop, np.random.default_rng([base, i, stream]),
                   np.random.default_rng([base, i, stream + 1]))
        for (a, sc), (acc, acc_yes, dis, dis_yes, yes) in out["t"].items():
            k = f"{a}_{sc}_"
            if acc:
                tot[k + "acc_claims"] += 1
                tot[k + "acc_rows"] += acc
                tot[k + "acc_miss"] += not DS.meets(acc_yes, acc)
            if dis:
                tot[k + "dis_claims"] += 1
                tot[k + "dis_rows"] += dis
                tot[k + "dis_miss"] += bool(yes) and not DS.meets(yes - dis_yes, yes)
        for (a, sc), (lo, hi, method, yes) in out["c"].items():
            k = f"{a}_{sc}_"
            tot[k + "methods"][method] = tot[k + "methods"].get(method, 0) + 1
            if lo is None:
                tot[k + "none"] += 1
            else:
                tol = 1e-9 * len(p)
                tot[k + "covered"] += lo - tol <= yes <= hi + tol
                tot[k + "width"] += (hi - lo) / out["size"][sc]       # as a share of that scope's rows
        for sc in SCOPES:
            tot[f"{sc}_size"] += out["size"][sc]
        if out["positives"] < NEED:
            for a in T_ARMS:
                tot[f"{a}_few_dis_claims"] += out["claims"][a][1]
    acc_best, dis_best = DS.achievable(p, y)
    row = {k: cell[k] for k in ("domain", "atom", "decider", "family", "ref")}
    row.update(setting=setting, set=set_name, clustering=clustering, rows=len(p), yes=int(y.sum()), draws=draws,
               clusters=cell["codes"][clustering][1], achievable_accept=acc_best, achievable_dismiss=dis_best)
    row.update(tot)
    return row


def _job(args):
    return run_cell(*args)


# ============================================================================== the rule


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def threshold_tests(rows, arm, scope="grown", divisor=CELLS):
    a = ALPHA / divisor
    out = {}
    for side in ("acc", "dis"):
        key = f"{arm}_{scope}_{side}_miss"
        mean = _mean(r[key] / r["draws"] for r in rows)
        worse = [DS._name(r) for r in rows if DS.upper_tail(r[key], r["draws"], 0.05) < a]
        out["precision" if side == "acc" else "recall"] = {"mean_miss": mean, "significantly_above": worse,
                                                           "passes": mean <= 0.05 and not worse}
    out["passes"] = out["precision"]["passes"] and out["recall"]["passes"]
    return out


def count_tests(rows, arm, scope="grown", divisor=CELLS):
    a = ALPHA / divisor
    key = f"{arm}_{scope}_covered"
    cov = _mean(r[key] / r["draws"] for r in rows)
    worse = [DS._name(r) for r in rows if DS.lower_tail(r[key], r["draws"], 0.95) < a]
    return {"mean_coverage": cov, "significantly_below": worse, "passes": cov >= 0.94 and not worse}


def kept(rows, arm, scope="grown"):
    """Rows accepted and dismissed, as a share of that scope's rows, averaged over cells."""
    return _mean((r[f"{arm}_{scope}_acc_rows"] + r[f"{arm}_{scope}_dis_rows"]) / r[f"{scope}_size"] for r in rows)


def width(rows, arm, scope="grown"):
    """The mean interval width, as a share of that scope's rows, averaged over cells."""
    return _mean(r[f"{arm}_{scope}_width"] / max(1, r["draws"] - r[f"{arm}_{scope}_none"]) for r in rows)


def rule(by_set):
    """The rule fixed in issue #54, on {set: rows} for the primary setting."""
    out = {"thresholds": {}, "counts": {}}
    t_pg = {s: threshold_tests(r, "PG") for s, r in by_set.items()}
    c_pg = {s: count_tests(r, "PG") for s, r in by_set.items()}
    out["thresholds"]["PG"], out["counts"]["PG"] = t_pg, c_pg
    out["thresholds"]["pg_passes"] = all(v["passes"] for v in t_pg.values())
    out["counts"]["pg_passes"] = all(v["passes"] for v in c_pg.values())
    all_rows = [x for r in by_set.values() for x in r]
    pg_keep, pg_width = kept(all_rows, "PG"), width(all_rows, "PG")
    arms = {}
    for arm in ("DE", "CB"):
        tests = {s: threshold_tests(r, arm) for s, r in by_set.items()}
        arms[arm] = {"tests": tests, "valid": all(v["passes"] for v in tests.values()), "kept": kept(all_rows, arm)}
    out["thresholds"].update(arms=arms, pg_kept=pg_keep)
    cr = {s: count_tests(r, "CR") for s, r in by_set.items()}
    out["counts"].update(arms={"CR": {"tests": cr, "valid": all(v["passes"] for v in cr.values()),
                                      "width": width(all_rows, "CR")}}, pg_width=pg_width)
    if out["thresholds"]["pg_passes"]:
        out["thresholds"]["decision"] = "PG passes: nothing to build"
    else:
        valid = [a for a in ("DE", "CB") if arms[a]["valid"]]
        best = max(valid, key=lambda a: arms[a]["kept"]) if valid else None
        if best and arms[best]["kept"] >= 0.5 * pg_keep:
            out["thresholds"]["decision"] = f"build {best}"
        elif best:
            out["thresholds"]["decision"] = f"examined, not built: {best} keeps under half of PG"
        else:
            out["thresholds"]["decision"] = "examined, not built: no arm is valid"
    if out["counts"]["pg_passes"]:
        out["counts"]["decision"] = "PG passes: nothing to build"
    else:
        a = out["counts"]["arms"]["CR"]
        if a["valid"] and a["width"] <= 2 * pg_width:
            out["counts"]["decision"] = "build CR"
        elif a["valid"]:
            out["counts"]["decision"] = "examined, not built: CR's intervals are over twice PG's width"
        else:
            out["counts"]["decision"] = "examined, not built: CR is not valid"
    return out


def summary_table(rows):
    """Mean rates per arm and scope, over the cells."""
    out = {}
    for a in T_ARMS:
        for sc in SCOPES:
            out[f"{a}/{sc}"] = {
                "precision_miss": _mean(r[f"{a}_{sc}_acc_miss"] / r["draws"] for r in rows),
                "recall_miss": _mean(r[f"{a}_{sc}_dis_miss"] / r["draws"] for r in rows),
                "accept_claims": _mean(r[f"{a}_{sc}_acc_claims"] / r["draws"] for r in rows),
                "kept": kept(rows, a, sc)}
        out[f"{a}/grown"]["recall_claims_few_yes"] = _mean(r[f"{a}_few_dis_claims"] / r["draws"] for r in rows)
    for a, sc in (("PG", "grown"), ("PG", "table"), ("CR", "grown")):
        out.setdefault(f"{a}/{sc}", {}).update(coverage=_mean(r[f"{a}_{sc}_covered"] / r["draws"] for r in rows),
                                               width=width(rows, a, sc))
    return out


def by_domain(rows):
    return {d: summary_table([r for r in rows if r["domain"] == d]) for d in DS.DOMAINS
            if any(r["domain"] == d for r in rows)}


# ============================================================================== run and report


def _pct(x, digits=1):
    return DS._pct(x, digits)


def report(verdict, tables, notes, elapsed, draws):
    v, t = verdict, tables
    lines = [
        "# Guarantees when a table grows by new clusters (#54)",
        "",
        f"DecideSQL's {len(t['primary/selection']['rows'])} cells, {draws} draws per cell and set, 200 labels drawn "
        f"from the table at labelling time (a quarter of the rows, whole clusters in random order), 90 % targets at "
        f"α = 0.05. No model calls. {elapsed / 60:.1f} minutes.",
        "",
        "## The rule",
        "",
        "| part | PG on the grown table, selection | confirmation | decision |",
        "| --- | --- | --- | --- |",
    ]
    th, co = v["thresholds"], v["counts"]
    def tdesc(x):
        return (f"precision {_pct(x['precision']['mean_miss'], 2)} ({len(x['precision']['significantly_above'])} cells "
                f"significantly above 5 %), recall {_pct(x['recall']['mean_miss'], 2)} "
                f"({len(x['recall']['significantly_above'])})")
    def cdesc(x):
        return f"coverage {_pct(x['mean_coverage'])} ({len(x['significantly_below'])} cells significantly below 95 %)"
    lines.append(f"| thresholds | {tdesc(th['PG']['selection'])} | {tdesc(th['PG']['confirmation'])} | "
                 f"{th['decision']} |")
    lines.append(f"| counts | {cdesc(co['PG']['selection'])} | {cdesc(co['PG']['confirmation'])} | {co['decision']} |")
    lines += ["", "**The arms on the grown table** (both sets):", "",
              "| arm | selection | confirmation | valid | kept, or mean width |", "| --- | --- | --- | --- | --- |"]
    for a in ("DE", "CB"):
        x = th["arms"][a]
        lines.append(f"| {a} | {tdesc(x['tests']['selection'])} | {tdesc(x['tests']['confirmation'])} | "
                     f"{'yes' if x['valid'] else 'no'} | {_pct(x['kept'])} of rows (PG {_pct(th['pg_kept'])}) |")
    x = co["arms"]["CR"]
    lines.append(f"| CR | {cdesc(x['tests']['selection'])} | {cdesc(x['tests']['confirmation'])} | "
                 f"{'yes' if x['valid'] else 'no'} | {_pct(x['width'])} of rows (PG {_pct(co['pg_width'])}) |")
    sel = t["primary/selection"]["table"]
    lines += ["", "**Recall thresholds claimed from fewer labelled yes rows than Clopper–Pearson needs (29),** per draw, "
              "averaged over the cells (selection; a diagnostic added after a four-draw trial, not part of the rule): "
              + ", ".join(f"{a} {_pct(sel[f'{a}/grown']['recall_claims_few_yes'], 2)}" for a in T_ARMS) + "."]
    for name, label in (("primary/selection", "Selection"), ("primary/confirmation", "Confirmation"),
                        ("half/selection", "Growth from half the rows"),
                        ("date/selection", "Growth in date order (mixes new clusters with drift)")):
        if name not in t:
            continue
        lines += ["", f"## {label}", "", _rates_table(t[name]["table"])]
        if name == "primary/selection":
            lines += ["", "**By domain:**"]
            for d, tab in t[name]["by_domain"].items():
                lines += ["", f"*{d}*", "", _rates_table(tab)]
    other = [k for k in t if k.startswith("other:")]
    if other:
        lines += ["", "## Other clusters (selection draws, split and arms by that clustering)", ""]
        for k in other:
            lines += [f"*{k[6:]}* ({len(t[k]['rows'])} cells)", "", _rates_table(t[k]["table"]), ""]
    lines += ["", "## Data", "", "```", json.dumps(notes, indent=1, default=str), "```", ""]
    return "\n".join(lines)


def _rates_table(tab):
    rows = ["| arm / scope | precision misses | recall misses | rows kept | count coverage | count width |",
            "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for key, x in tab.items():
        rows.append(f"| {key} | {_pct(x.get('precision_miss'), 2)} | {_pct(x.get('recall_miss'), 2)} | "
                    f"{_pct(x.get('kept'))} | {_pct(x.get('coverage'))} | {_pct(x.get('width'))} |")
    return "\n".join(rows)


CSV_SKIP = ("PG_grown_methods", "PG_table_methods", "CR_grown_methods")


def run(data=DS.DATA, draws=DRAWS, workers=None, out=OUT, secondary=True):
    t0 = time.time()
    cells, notes = DS.build(data)
    k, knotes = keys(data)
    attach(cells, k)
    notes = {"decidesql": notes, "clusters": knotes,
             "clusters_per_cell": {d: sorted({c["codes"][PRIMARY[d]][1] for c in cells if c["domain"] == d})
                                   for d in DS.DOMAINS}}
    jobs = [(c, "primary", s, None, draws) for s in SETS for c in cells]
    if secondary:
        jobs += [(c, st, "selection", None, draws) for st in ("half", "date") for c in cells]
        jobs += [(c, "primary", "selection", o, draws) for c in cells for o in OTHER[c["domain"]]]
    rows = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count(), initializer=DS._fast) as ex:
        for i, row in enumerate(ex.map(_job, jobs, chunksize=1), 1):
            rows.append(row)
            if i % 50 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} cell runs, {(time.time() - t0) / 60:.1f} min", flush=True)
    groups = {}
    for r in rows:
        primary = r["clustering"] == PRIMARY[r["domain"]]
        key = f"{r['setting']}/{r['set']}" if primary else f"other:{r['domain']}/{r['clustering']}"
        groups.setdefault(key, []).append(r)
    verdict = rule({s: groups[f"primary/{s}"] for s in SETS})
    tables = {k: {"rows": v, "table": summary_table(v), "by_domain": by_domain(v)} for k, v in groups.items()}
    os.makedirs(out, exist_ok=True)
    cols = [c for c in rows[0] if c not in CSV_SKIP]
    with open(f"{out}/cells.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols + list(CSV_SKIP))
        for r in rows:
            w.writerow([r[c] for c in cols] + [json.dumps(r[c]) for c in CSV_SKIP])
    summary = {"draws": draws, "labels": N_LABELS, "target": TARGET, "alpha": ALPHA, "growth": GROWTH, "boot": BOOT,
               "verdict": verdict, "notes": notes,
               "tables": {k: {"table": v["table"], "by_domain": v["by_domain"]} for k, v in tables.items()}}
    with open(f"{out}/summary.json", "w") as f:
        json.dump(summary, f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(report(verdict, tables, notes, time.time() - t0, draws))
    return out
