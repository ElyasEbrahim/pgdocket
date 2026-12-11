"""Guarantees on 18 other deciders: DecideSQL's recorded decisions, no model calls (#51)

pgdocket's guarantees had been measured on one model (Jev) and two datasets. DecideSQL (arXiv 2612.00962) ships 1.0
million recorded decisions by 18 deciders (3 decision models, 12 LLMs, 3 small models) on vehicle complaints, movie
reviews and product reviews, with two references: the data's own labels, and a text reference read by a blind panel of
LLMs. Next to every answer DecideSQL shows numbers computed from probabilities calibrated on 200 labels: the expected
precision of an answer set, a recall estimate, and count intervals Σq ± 1.96·√Σq(1−q). Its report calls these numbers
optimistic (§8.3).

Every cell (domain × question × decider × reference) gets 500 draws. In each draw, both systems get 200 labels,
drawn as each is designed to draw them:
- pgdocket: 200 rows at random. `calibration.fit` runs at precision and recall targets of 0.90 with α = 0.05, and
  `estimate`'s count is computed as `docket.estimate()` gives it.
- DecideSQL: its stratified draw and its weighted Platt map.

The rule, fixed in issue #51 before any decision was compared with a label:
1. pgdocket's guarantees hold if all of these are true:
   - for precision and for recall separately, misses average at most 5.0 % over the cells;
   - no cell misses significantly more than 5 % (one-sided exact binomial test at 0.05 / 269);
   - `estimate`'s intervals contain the count in at least 94 % of draws on average, with no cell significantly
     below 95 %.
2. DecideSQL's numbers leave a gap if, on average over the cells, any of these is true:
   - its expected-precision rule misses in more than 10 % of draws;
   - its recall-estimate rule misses in more than 10 % of draws;
   - its intervals contain the count in fewer than 90 % of draws.
3. The cost: rows accepted or dismissed, as a share of the most that any threshold on P(yes) could accept or
   dismiss while still meeting the target.

The data (`--data`, git-ignored, not redistributed):
  repo/                          DecideSQL at commit 96aaac7: decisions, text reference, Vehicles and its labels
  sources/movies/movie.zip       Rotten Tomatoes reviews (Kaggle, version 4), for the critic's verdict
  sources/products/electronics_head250k.jsonl   Amazon Reviews 2023 Electronics, first 250,000 lines, for the stars

Checks and safety:
- Each source is checked by SHA-256, and each rebuilt text against DecideSQL's SHA-1 key.
- Downloaded files are data, and nothing in them is run. DecideSQL's draw and map are reimplemented from its
  calibration.py (the `ds_*` functions), and the study reads the files under `python -I`.
- Only summaries are written, never a text or an item's label.
"""
import csv
import hashlib
import io
import json
import math
import os
import re
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

from pgdocket import betting, calibration
from pgdocket import estimate as E
from pgdocket import metrics as M

OUT = "results/decidesql"
DATA = "data/raw/decidesql"
COMMIT = "96aaac7bb991dbd15639b513da44ed26457a3f33"
DOMAINS = ("vehicles", "movies", "products")
REFS = ("data", "text")
N_LABELS = 200            # DecideSQL's default budget per question
DRAWS = 500
TARGET = 0.90             # the precision and recall targets
ALPHA = 0.05              # pgdocket's guarantees; the count intervals are at 1 - ALPHA
Z_DS = 1.96               # DecideSQL's count interval (its report, §8.3)
CELLS = 269               # fixed in the issue: the Bonferroni divisor
BARS = {"miss": 0.05, "coverage": 0.94, "nominal": 0.95, "gap_miss": 0.10, "gap_coverage": 0.90}
SHA256 = {
    "rotten_tomatoes_movies.csv": "7a2e0e33d77def8b5da502227d9465a07c4131055c5a4c55d0653e2a490512bf",
    "rotten_tomatoes_movie_reviews.csv": "fce65e53761e807276a16a2f1409da13148450036518323b2b37202142cb322f",
    "electronics_head250k.jsonl": "68528fed721ea793929211c9948fdbfa9692966da86b6666aa1d90026dd81f22",
}
VEHICLE_FORM = ("fire", "crash", "injury", "towed", "police", "medical")
COMPONENTS = {"brakes": "SERVICE BRAKES", "airbags": "AIR BAGS", "steering": "STEERING"}
SPEC = {"kind": "noul", "question": "a DecideSQL predicate"}
SYSTEMS = ("pg", "ds")


# ============================================================================== the data


def text_key(text):
    """DecideSQL's key of a text in its decision store and items files (`util.h`): a 20-hex SHA-1 prefix."""
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:20]


TAGS = re.compile(r"<br\s*/?>", re.I)
AUTO_TITLE = re.compile(r"^\s*(one|two|three|four|five)\s+stars?\s*$", re.I)


def _clean(s):
    if not isinstance(s, str):
        return ""
    return re.sub(r"[ \t]+", " ", TAGS.sub("\n", s)).strip()


def product_text(title, body):
    """A review's text, built the way DecideSQL's Products builder builds it:
    - <br> tags become newlines and runs of spaces become one;
    - a title that only names the stars ("Five Stars") is dropped;
    - the title and the body go on two lines."""
    t = _clean(title)
    t = "" if AUTO_TITLE.match(t) else t
    b = _clean(body)
    return f"{t}\n{b}" if t else b


def _sha256_file(f):
    d = hashlib.sha256()
    for chunk in iter(lambda: f.read(1 << 20), b""):
        d.update(chunk)
    return d.hexdigest()


def check_sources(data):
    """Each downloaded source against the SHA-256 that DecideSQL publishes for it. Raises on any difference."""
    with zipfile.ZipFile(f"{data}/sources/movies/movie.zip") as z:
        for name in ("rotten_tomatoes_movies.csv", "rotten_tomatoes_movie_reviews.csv"):
            with z.open(name) as f:
                got = _sha256_file(f)
            if got != SHA256[name]:
                raise SystemExit(f"{name}: sha256 {got}, expected {SHA256[name]}")
    name = "electronics_head250k.jsonl"
    with open(f"{data}/sources/products/{name}", "rb") as f:
        got = _sha256_file(f)
    if got != SHA256[name]:
        raise SystemExit(f"{name}: sha256 {got}, expected {SHA256[name]}")


def movie_reviews(rows, ids):
    """{reviewId: (text, positive)} for the items' ids. Reviews are kept the way DecideSQL's Movies builder keeps
    them: a text of 30 or more characters, a fresh or rotten verdict, and the first such row of each reviewId.
    `rows` are the CSV's rows as dicts."""
    out = {}
    for r in rows:
        text, verdict = r.get("reviewText") or "", r.get("scoreSentiment")
        if len(text) < 30 or verdict not in ("POSITIVE", "NEGATIVE"):
            continue
        try:
            rid = int(r["reviewId"])
        except (TypeError, ValueError):
            continue
        if rid in ids and rid not in out:
            out[rid] = (text, int(verdict == "POSITIVE"))
    return out


def product_labels(lines, keys):
    """{text key: (positive, negative)} for the given keys, from the reviews DecideSQL's Products builder keeps:
    a text of 30 or more characters and 1 to 5 stars. Positive means 4 or 5 stars; negative means 1 or 2.

    Returns the labels and, separately, the keys whose reviews disagree. Those keys get no label."""
    seen = {}
    for line in lines:
        r = json.loads(line)
        stars = r.get("rating")
        if stars not in (1.0, 2.0, 3.0, 4.0, 5.0):
            continue
        text = product_text(r.get("title"), r.get("text"))
        if len(text) < 30:
            continue
        k = text_key(text)
        if k in keys:
            seen.setdefault(k, set()).add((int(stars >= 4), int(stars <= 2)))
    labels = {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}
    return labels, sorted(k for k, v in seen.items() if len(v) > 1)


def _table(path, columns=None):
    import pyarrow.parquet as pq
    return pq.read_table(path, columns=columns)


def _items(root, domain):
    t = _table(f"{root}/data/{domain}/items.parquet", ["item_id", "ih"])
    return dict(zip(t["item_id"].to_pylist(), t["ih"].to_pylist()))


def data_labels(root, data, domain, notes):
    """{question: {item_id: 0/1}}: the labels that came with the data.

    - Vehicles: from the repository (the complaint form, and NHTSA's component codes).
    - Movies: rebuilt from the source and matched by reviewId.
    - Products: rebuilt from the source and matched by text.

    Movies and Products keep an item only when its rebuilt text has the item's SHA-1 key."""
    if domain == "vehicles":
        t = _table(f"{root}/data/vehicles/complaint.parquet", ["cid"] + [f"g_{a}" for a in VEHICLE_FORM])
        cids = t["cid"].to_pylist()
        out = {a: {c: int(v) for c, v in zip(cids, t[f"g_{a}"].to_pylist())} for a in VEHICLE_FORM}
        comp = _table(f"{root}/data/vehicles/complaint_component.parquet", ["cid", "component"])
        pairs = list(zip(comp["cid"].to_pylist(), comp["component"].to_pylist()))
        for a, code in COMPONENTS.items():
            has = {c for c, x in pairs if x == code}
            out[a] = {c: int(c in has) for c in cids}
        return out
    items = _items(root, domain)
    if domain == "movies":
        csv.field_size_limit(1 << 26)                     # pandas, which DecideSQL's builder uses, has no such limit
        with zipfile.ZipFile(f"{data}/sources/movies/movie.zip") as z, \
                z.open("rotten_tomatoes_movie_reviews.csv") as raw:
            got = movie_reviews(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline="")), set(items))
        lab = {i: got[i][1] for i, k in items.items() if i in got and text_key(got[i][0]) == k}
        notes[domain] = {"items": len(items), "matched": len(lab), "no review": sum(i not in got for i in items),
                         "text differs": sum(i in got and text_key(got[i][0]) != k for i, k in items.items())}
        return {"positive": lab}
    with open(f"{data}/sources/products/electronics_head250k.jsonl", encoding="utf-8") as f:
        got, conflicts = product_labels(f, set(items.values()))
    pos = {i: got[k][0] for i, k in items.items() if k in got}
    neg = {i: got[k][1] for i, k in items.items() if k in got}
    bad = set(conflicts)
    notes[domain] = {"items": len(items), "matched": len(pos), "labels disagree": sum(k in bad for k in items.values()),
                     "no review": sum(k not in got and k not in bad for k in items.values())}
    return {"positive": pos, "negative": neg}


def text_reference(root, domain):
    """{question: {item_id: 0/1}}: the strict text reference, in which ambiguous counts as no. Items without a value
    are left out."""
    t = _table(f"{root}/data/references/{domain}.parquet", ["item_id", "atom", "value"])
    out = {}
    for i, a, v in zip(t["item_id"].to_pylist(), t["atom"].to_pylist(), t["value"].to_pylist()):
        if v is not None and not math.isnan(v):
            if v not in (0.0, 1.0):
                raise ValueError(f"{domain}/{a}/{i}: text reference {v} is not 0 or 1")
            out.setdefault(a, {})[i] = int(v)
    return out


def decisions(root, domain):
    """{(question, decider): {item_id: P(yes)}} for the decisions answered yes or no. Also returns the count of
    refused or unreadable decisions per (question, decider)."""
    t = _table(f"{root}/data/decisions/{domain}.parquet", ["item_id", "atom", "decider", "p", "answer"])
    out, refused = {}, {}
    for i, a, d, p, code in zip(t["item_id"].to_pylist(), t["atom"].to_pylist(), t["decider"].to_pylist(),
                                t["p"].to_pylist(), t["answer"].to_pylist()):
        cell = out.setdefault((a, d), {})
        if code not in (0, 1) or p is None or not math.isfinite(p):
            refused[(a, d)] = refused.get((a, d), 0) + 1
            continue
        if i in cell:
            raise ValueError(f"{domain}/{a}/{d}: item {i} decided twice")
        cell[i] = float(p)
    return out, refused


def build(data=DATA, check=True):
    """Every cell: domain, question, decider, family, reference, and P(yes) and labels on the rows that have both.

    Also returns notes on what was left out: refused decisions, unmatched texts, and reviews with two labels."""
    root = f"{data}/repo"
    if check:
        check_sources(data)
    family = {k: v["family"] for k, v in json.load(open(f"{root}/data/deciders.json")).items()}
    cells, notes = [], {"sources": {}, "refused": {}, "unlabelled": {}}
    for domain in DOMAINS:
        dec, refused = decisions(root, domain)
        refs = {"data": data_labels(root, data, domain, notes["sources"]), "text": text_reference(root, domain)}
        notes["refused"][domain] = sum(refused.values())
        for (atom, decider), ps in sorted(dec.items()):
            for ref in REFS:
                lab = refs[ref].get(atom)
                if lab is None:
                    continue
                ids = sorted(i for i in ps if i in lab)
                key = f"{domain}/{ref}"
                notes["unlabelled"][key] = notes["unlabelled"].get(key, 0) + len(ps) - len(ids)
                cells.append({"domain": domain, "atom": atom, "decider": decider, "family": family[decider],
                              "ref": ref, "p": np.array([ps[i] for i in ids], float),
                              "y": np.array([lab[i] for i in ids], int), "ids": ids})   # ids: for #54's clusters
    return cells, notes


# ============================================================================== DecideSQL's calibration
# Reimplemented from decide_sql/calibration.py and util.py at commit 96aaac7 (Apache-2.0), not imported or run.

EPS = 1e-4


def ds_logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def ds_sigmoid(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def ds_platt(p, y, w=None, iters=100):
    """DecideSQL's Platt map (a, b), q = sigmoid(a·logit p + b). It minimises Σ w·logloss + a²/2, which is
    logistic regression on logit p with C = 1 and only the slope penalised. It is solved by Newton's method with
    backtracking. Raises when the labels hold one class only, as DecideSQL does."""
    x = ds_logit(p)
    y = np.asarray(y, float)
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    if len(y) == 0 or y.min() == y.max():
        raise ValueError("the labels have one class only; label at least one yes and one no")

    def f(a, b):
        z = a * x + b
        return float(np.dot(w, np.logaddexp(0, z) - y * z) + 0.5 * a * a)

    a, b = 0.0, float(np.log((np.dot(w, y) + 0.5) / (np.dot(w, 1 - y) + 0.5)))
    fa = f(a, b)
    for _ in range(iters):
        q = ds_sigmoid(a * x + b)
        r = w * (q - y)
        g = np.array([np.dot(r, x) + a, r.sum()])
        s = w * q * (1 - q)
        H = np.array([[np.dot(s, x * x) + 1.0, np.dot(s, x)], [np.dot(s, x), s.sum() + 1e-9]])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = g / (np.abs(np.diag(H)) + 1.0)
        t = 1.0
        while t > 1e-8:
            na, nb = a - t * step[0], b - t * step[1]
            fn = f(na, nb)
            if fn <= fa - 1e-4 * t * float(np.dot(g, step)):
                break
            t *= 0.5
        if t <= 1e-8:
            break
        a, b, conv = na, nb, abs(fa - fn) < 1e-12 * max(1.0, abs(fa))
        fa = fn
        if conv or np.abs(t * step).max() < 1e-10:
            break
    return float(a), float(b)


def ds_stratified(p, n, rng):
    """DecideSQL's label draw: the indices of n labelled items and their inverse-inclusion weights. It draws equally
    from five quantile strata of p, so that rare questions still get positives."""
    p = np.asarray(p, float)
    strata = np.array_split(np.argsort(p, kind="stable"), 5)
    per = max(1, n // 5)
    idx, w = [], []
    for s in strata:
        take = rng.choice(s, size=min(per, len(s)), replace=False)
        idx.append(take)
        w.append(np.full(len(take), len(s) / max(1, len(take))))
    return np.concatenate(idx), np.concatenate(w)


def _ranked(q, y):
    """Every answer set {q ≥ v} for a distinct value v, from the highest q down. Ties go together, since an answer
    set {q > τ} cannot split them. Returns Σq, the yes rows and the row count of each set."""
    q = np.asarray(q, float)
    o = np.argsort(-q, kind="stable")
    qs, ys = q[o], np.asarray(y)[o]
    ends = np.flatnonzero(np.r_[qs[1:] != qs[:-1], True])
    return np.cumsum(qs)[ends], np.cumsum(ys)[ends], ends + 1


def expected_precision_set(q, y, target=TARGET):
    """DecideSQL's expected precision, Σ_A q / |A|, used as a rule: take the largest answer set that reads at least
    `target`. Returns that set's rows and yes rows, or (0, 0) when no set reads that high."""
    sq, sy, rows = _ranked(q, y)
    ok = np.flatnonzero(sq / rows >= target)
    if not len(ok):
        return 0, 0
    return int(rows[ok[-1]]), int(sy[ok[-1]])


def recall_estimate_set(q, y, target=TARGET):
    """DecideSQL's recall estimate, Σ_A q / Σq, used as a rule: take the smallest answer set that reads at least
    `target`, and dismiss the rows outside it. Returns the rows kept and the yes rows among them."""
    sq, sy, rows = _ranked(q, y)
    if sq[-1] <= 0:
        return len(q), int(np.sum(y))
    j = int(np.flatnonzero(sq / sq[-1] >= target)[0])
    return int(rows[j]), int(sy[j])


def ds_draw(p, y, rng):
    """One draw for DecideSQL: its 200 stratified labels, its map, and its three numbers on the whole cell.

    The numbers are the expected-precision set, the recall-estimate set, and Σq ± 1.96·√Σq(1−q). With one class
    only, no map can be fitted, and q is the decider's own P(yes), as DecideSQL's engine returns it."""
    idx, w = ds_stratified(p, N_LABELS, rng)
    try:
        a, b = ds_platt(p[idx], y[idx], w)
        q, mapped = ds_sigmoid(a * ds_logit(p) + b), True
    except ValueError:
        q, mapped = np.asarray(p, float), False
    acc, acc_yes = expected_precision_set(q, y)
    kept, kept_yes = recall_estimate_set(q, y)
    s, v = float(q.sum()), float((q * (1 - q)).sum())
    half = Z_DS * math.sqrt(v)
    return {"acc": acc, "acc_yes": acc_yes, "dis": len(p) - kept, "dis_yes": int(np.sum(y)) - kept_yes,
            "lo": s - half, "hi": s + half, "method": "normal" if mapped else "no map"}


# ============================================================================== pgdocket


def _fast():
    """Memoise pgdocket's Clopper–Pearson bound: it gives the same values, each computed once per (k, n, α). The draws
    ask for the same few thousand bounds over and over. `precision_threshold` and `recall_threshold` look it up in
    `metrics` when they run, so they get the memoised one."""
    if not hasattr(M.clopper_pearson_lower, "cache_info"):
        M.clopper_pearson_lower = lru_cache(maxsize=None)(M.clopper_pearson_lower)


class Population:
    """A cell's rows sorted by P(yes), so that rows and yes rows below any threshold can be counted in O(log n)."""

    def __init__(self, p, y):
        o = np.argsort(p, kind="stable")
        self.p, self.cy = np.asarray(p, float)[o], np.concatenate([[0], np.cumsum(np.asarray(y)[o])])
        self.n, self.yes = len(p), int(np.sum(y))

    def below(self, t):
        """Rows with P(yes) < t, and the yes rows among them."""
        i = int(np.searchsorted(self.p, t, "left"))
        return i, int(self.cy[i])


def view(cal, pop):
    """What pgdocket's view does with a calibration on a cell's rows, as `calibration.auto` and `noul_answer` decide
    row by row:
    - rows at or above `threshold` are answered "yes" without review;
    - rows below `recall_threshold` (and not above the other) are answered "no" without review.
    Returns rows accepted, yes rows among them, rows dismissed, yes rows among them."""
    t, r = cal.get("threshold"), cal.get("recall_threshold")
    acc = acc_yes = dis = dis_yes = 0
    if t is not None:
        b, by = pop.below(t)
        acc, acc_yes = pop.n - b, pop.yes - by
    if r is not None:
        dis, dis_yes = pop.below(r if t is None else min(r, t))
    return acc, acc_yes, dis, dis_yes


def pg_count(p, y, idx):
    """`estimate`'s interval on the number of yes rows, as `docket.estimate()` gives it. It uses labels drawn at
    random, in draw order, and the decider's own answers (yes when P(yes) ≥ 0.5):
    - PPI++ when the labels hold at least MIN_EACH_SIDE rows each way;
    - otherwise the betting interval;
    - if betting rejects every share, the normal interval stays (flagged); if there is no normal interval either,
      there is no interval at all, which counts as a miss.
    Returns (low, high, method)."""
    n_rows = len(p)
    f = (np.asarray(p) >= 0.5).astype(float)
    labelled = np.zeros(n_rows, bool)
    labelled[idx] = True
    yl, fl = np.asarray(y)[idx].astype(float), f[idx]
    k = int(yl.sum())
    lo = hi = method = None
    reliable = False
    if 0 < k < len(yl):
        r = E.ppi_share(f[~labelled], fl, yl, 1 - ALPHA)
        lo, hi, method, reliable = r["ci_low"] * n_rows, r["ci_high"] * n_rows, "normal", r["reliable"]
    if not reliable:
        ci = betting.interval(yl, fl, float(f.sum()), n_rows, alpha=ALPHA)
        if ci is not None:
            lo, hi, method = ci[0] * n_rows, ci[1] * n_rows, "betting"
    return lo, hi, method


def pg_draw(p, y, pop, rng):
    """One draw for pgdocket: 200 labels at random, then `calibration.fit` at precision and recall targets of 0.90,
    the view's decisions on the whole cell, and `estimate`'s count."""
    idx = rng.choice(pop.n, size=N_LABELS, replace=False)
    cal = calibration.fit(SPEC, [{"noul": float(x)} for x in p[idx]], [bool(v) for v in y[idx]], TARGET, ALPHA,
                          recall_target=TARGET)
    acc, acc_yes, dis, dis_yes = view(cal, pop)
    lo, hi, method = pg_count(p, y, idx)
    return {"acc": acc, "acc_yes": acc_yes, "dis": dis, "dis_yes": dis_yes, "lo": lo, "hi": hi, "method": method}


# ============================================================================== the study


def meets(k, n, target=TARGET):
    """k of n at least at the target, as every precision and recall here is judged."""
    return k >= target * n - 1e-9 * n


def achievable(p, y, target=TARGET):
    """The yardstick for the cost, as shares of the cell's rows:
    - the most rows any threshold on P(yes) can accept as yes with precision ≥ target;
    - the most rows it can dismiss as no with recall ≥ target."""
    sp, sy, rows = _ranked(p, y)
    n, yes = len(p), int(np.sum(y))
    ok = [int(r) for k, r in zip(sy, rows) if meets(int(k), int(r), target)]
    accept = max(ok) if ok else 0
    dismiss = n - min(int(r) for k, r in zip(sy, rows) if meets(int(k), yes, target)) if yes else n
    return accept / n, dismiss / n


def _seed(cell):
    name = "|".join(cell[k] for k in ("domain", "atom", "decider", "ref"))
    return int(hashlib.sha256(name.encode()).hexdigest()[:12], 16)


def run_cell(cell, draws=DRAWS):
    """A cell's draws, summed: per system, how often it claims and misses on each side, how much it accepts or
    dismisses, and how its count intervals cover."""
    _fast()
    p, y = cell["p"], cell["y"]
    pop = Population(p, y)
    n, yes = pop.n, pop.yes
    base = _seed(cell)
    tot = {s: {"acc_claims": 0, "acc_miss": 0, "acc_rows": 0, "dis_claims": 0, "dis_miss": 0, "dis_rows": 0,
               "covered": 0, "none": 0, "width": 0.0, "methods": {},
               # diagnostics added after the results (#51's report says so): they change no draw
               "acc_short": 0, "acc_prec": 0.0, "dis_short": 0, "dis_rec": 0.0, "too_high": 0, "too_low": 0,
               "covered_by": {}} for s in SYSTEMS}
    for i in range(draws):
        for s, out in (("pg", pg_draw(p, y, pop, np.random.default_rng([base, i, 0]))),
                       ("ds", ds_draw(p, y, np.random.default_rng([base, i, 1])))):
            t = tot[s]
            if out["acc"]:
                t["acc_claims"] += 1
                t["acc_rows"] += out["acc"]
                t["acc_miss"] += not meets(out["acc_yes"], out["acc"])
                t["acc_short"] += not meets(out["acc_yes"], out["acc"], TARGET - 0.05)
                t["acc_prec"] += out["acc_yes"] / out["acc"]
            if out["dis"]:
                t["dis_claims"] += 1
                t["dis_rows"] += out["dis"]
                t["dis_miss"] += bool(yes) and not meets(yes - out["dis_yes"], yes)
                t["dis_short"] += bool(yes) and not meets(yes - out["dis_yes"], yes, TARGET - 0.05)
                t["dis_rec"] += (yes - out["dis_yes"]) / yes if yes else 1.0
            t["methods"][out["method"]] = t["methods"].get(out["method"], 0) + 1
            if out["lo"] is None:
                t["none"] += 1
            else:
                hit = out["lo"] - 1e-9 * n <= yes <= out["hi"] + 1e-9 * n
                t["covered"] += hit
                t["too_high"] += out["lo"] - 1e-9 * n > yes
                t["too_low"] += out["hi"] + 1e-9 * n < yes
                t["width"] += out["hi"] - out["lo"]
                t["covered_by"][out["method"]] = t["covered_by"].get(out["method"], 0) + hit
    acc_best, dis_best = achievable(p, y)
    row = {k: cell[k] for k in ("domain", "atom", "decider", "family", "ref")}
    row.update(rows=n, yes=yes, draws=draws, achievable_accept=acc_best, achievable_dismiss=dis_best)
    for s, t in tot.items():
        row.update({f"{s}_{k}": v for k, v in t.items()})
    return row


def upper_tail(k, n, p):
    """P(X ≥ k) for X ~ Binomial(n, p), exactly."""
    return float(sum(math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k, n + 1)))


def lower_tail(k, n, p):
    """P(X ≤ k) for X ~ Binomial(n, p), exactly."""
    return float(sum(math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(0, k + 1)))


def rates(c, s):
    """A cell's rates for system s: misses on each side, coverage and width of the count, and rows accepted and
    dismissed. Rates are per draw, and shares of rows are per draw too."""
    d, n = c["draws"], c["rows"]
    return {"acc_miss": c[f"{s}_acc_miss"] / d, "dis_miss": c[f"{s}_dis_miss"] / d,
            "coverage": c[f"{s}_covered"] / d, "acc_claims": c[f"{s}_acc_claims"] / d,
            "dis_claims": c[f"{s}_dis_claims"] / d, "accept": c[f"{s}_acc_rows"] / (d * n),
            "dismiss": c[f"{s}_dis_rows"] / (d * n),
            "width": c[f"{s}_width"] / max(1, d - c[f"{s}_none"]) / n}


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def rule(cells, divisor=CELLS):
    """The rule fixed in issue #51, applied to the cells' sums."""
    a = ALPHA / divisor
    out = {"cells": len(cells), "divisor": divisor, "per_cell_level": a}
    pg = {}
    for side, key in (("precision", "acc_miss"), ("recall", "dis_miss")):
        mean = _mean(c[f"pg_{key}"] / c["draws"] for c in cells)
        worse = [c for c in cells if upper_tail(c[f"pg_{key}"], c["draws"], BARS["miss"]) < a]
        pg[side] = {"mean_miss": mean, "cells_significantly_above": [_name(c) for c in worse],
                    "holds": mean <= BARS["miss"] and not worse}
    cov = _mean(c["pg_covered"] / c["draws"] for c in cells)
    worse = [c for c in cells if lower_tail(c["pg_covered"], c["draws"], BARS["nominal"]) < a]
    pg["counts"] = {"mean_coverage": cov, "cells_significantly_below": [_name(c) for c in worse],
                    "holds": cov >= BARS["coverage"] and not worse}
    out["pgdocket"] = pg
    out["guarantees_hold"] = all(v["holds"] for v in pg.values())
    gap = {"precision_mean_miss": _mean(c["ds_acc_miss"] / c["draws"] for c in cells),
           "recall_mean_miss": _mean(c["ds_dis_miss"] / c["draws"] for c in cells),
           "counts_mean_coverage": _mean(c["ds_covered"] / c["draws"] for c in cells)}
    gap["gap"] = (gap["precision_mean_miss"] > BARS["gap_miss"] or gap["recall_mean_miss"] > BARS["gap_miss"]
                  or gap["counts_mean_coverage"] < BARS["gap_coverage"])
    out["decidesql"] = gap
    cost = {}
    for s in SYSTEMS:
        acc, dis = _mean(rates(c, s)["accept"] for c in cells), _mean(rates(c, s)["dismiss"] for c in cells)
        cost[s] = {"accept": acc, "dismiss": dis}
    best_acc, best_dis = _mean(c["achievable_accept"] for c in cells), _mean(c["achievable_dismiss"] for c in cells)
    cost["achievable"] = {"accept": best_acc, "dismiss": best_dis}
    for s in SYSTEMS:
        cost[s]["accept_of_achievable"] = cost[s]["accept"] / best_acc if best_acc else float("nan")
        cost[s]["dismiss_of_achievable"] = cost[s]["dismiss"] / best_dis if best_dis else float("nan")
    out["cost"] = cost
    return out


def _name(c):
    return f"{c['domain']}/{c['atom']}/{c['decider']}/{c['ref']}"


def breakdown(cells, by):
    """Mean rates by a column (domain, family or reference)."""
    out = {}
    for v in sorted({c[by] for c in cells}):
        part = [c for c in cells if c[by] == v]
        out[v] = {"cells": len(part), "achievable_accept": _mean(c["achievable_accept"] for c in part),
                  "achievable_dismiss": _mean(c["achievable_dismiss"] for c in part)}
        for s in SYSTEMS:
            r = [rates(c, s) for c in part]
            out[v][s] = {k: _mean(x[k] for x in r) for k in r[0]}
    return out


# ============================================================================== report


def _pct(x, digits=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{digits}f} %"


def report(cells, notes, verdict, elapsed, diag=None, examined=None):
    pg, ds, cost = verdict["pgdocket"], verdict["decidesql"], verdict["cost"]
    lines = [
        "# Guarantees on 18 other deciders: DecideSQL's recorded decisions (#51)",
        "",
        f"DecideSQL at commit {COMMIT[:7]}, {len(cells)} cells, {cells[0]['draws'] if cells else 0} draws each, "
        f"{N_LABELS} labels per draw and system. No model call. {elapsed / 60:.1f} minutes.",
        "",
        "## The rule (issue #51)",
        "",
        f"1. **pgdocket's guarantees hold: {'yes' if verdict['guarantees_hold'] else 'no'}.**",
        f"   - Precision: misses average {_pct(pg['precision']['mean_miss'], 2)} (bar 5.0 %); cells significantly "
        f"above 5 %: {len(pg['precision']['cells_significantly_above'])}.",
        f"   - Recall: misses average {_pct(pg['recall']['mean_miss'], 2)} (bar 5.0 %); cells significantly above "
        f"5 %: {len(pg['recall']['cells_significantly_above'])}.",
        f"   - Counts: intervals cover in {_pct(pg['counts']['mean_coverage'], 2)} of draws on average (bar 94 %); "
        f"cells significantly below 95 %: {len(pg['counts']['cells_significantly_below'])}.",
        f"2. **DecideSQL's numbers leave a gap: {'yes' if ds['gap'] else 'no'}.**",
        f"   - Expected-precision rule: misses average {_pct(ds['precision_mean_miss'])} (gap above 10 %).",
        f"   - Recall-estimate rule: misses average {_pct(ds['recall_mean_miss'])} (gap above 10 %).",
        f"   - Count intervals: cover in {_pct(ds['counts_mean_coverage'])} of draws (gap below 90 %).",
        "3. **The cost**, as rows accepted as yes or dismissed as no, averaged over the cells:",
        "",
        "| | accepted | of achievable | dismissed | of achievable |",
        "|---|---|---|---|---|",
        f"| achievable (any threshold meeting the target) | {_pct(cost['achievable']['accept'])} | 100 % | "
        f"{_pct(cost['achievable']['dismiss'])} | 100 % |",
        f"| pgdocket | {_pct(cost['pg']['accept'])} | {_pct(cost['pg']['accept_of_achievable'], 0)} | "
        f"{_pct(cost['pg']['dismiss'])} | {_pct(cost['pg']['dismiss_of_achievable'], 0)} |",
        f"| DecideSQL's rules | {_pct(cost['ds']['accept'])} | {_pct(cost['ds']['accept_of_achievable'], 0)} | "
        f"{_pct(cost['ds']['dismiss'])} | {_pct(cost['ds']['dismiss_of_achievable'], 0)} |",
        "",
    ]
    for by, title in (("domain", "By domain"), ("family", "By decider family"), ("ref", "By reference")):
        b = breakdown(cells, by)
        lines += [f"## {title}", "",
                  "| | cells | pg precision miss | pg recall miss | pg count cover | DS precision miss | "
                  "DS recall miss | DS count cover | pg accepts | DS accepts | achievable |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for v, r in b.items():
            lines.append(f"| {v} | {r['cells']} | {_pct(r['pg']['acc_miss'])} | {_pct(r['pg']['dis_miss'])} | "
                         f"{_pct(r['pg']['coverage'])} | {_pct(r['ds']['acc_miss'])} | {_pct(r['ds']['dis_miss'])} | "
                         f"{_pct(r['ds']['coverage'])} | {_pct(r['pg']['accept'])} | {_pct(r['ds']['accept'])} | "
                         f"{_pct(r['achievable_accept'])} |")
        lines.append("")
    worst = sorted(cells, key=lambda c: -max(c["pg_acc_miss"], c["pg_dis_miss"], c["draws"] - c["pg_covered"]))[:10]
    lines += ["## pgdocket's ten worst cells", "",
              "| cell | rows | yes | precision miss | recall miss | count cover | count methods |", "|---|---|---|---|---|---|---|"]
    for c in worst:
        r = rates(c, "pg")
        lines.append(f"| {_name(c)} | {c['rows']} | {_pct(c['yes'] / c['rows'])} | {_pct(r['acc_miss'])} | "
                     f"{_pct(r['dis_miss'])} | {_pct(r['coverage'])} | "
                     f"{', '.join(f'{k} {v}' for k, v in sorted(c['pg_methods'].items(), key=str))} |")
    if diag:
        g, d = diag["pg"], diag["ds"]
        lines += ["", "## Added after the results",
                  "",
                  "These read the results; the rule doesn't use them, and they change no draw.",
                  "",
                  "| | pgdocket | DecideSQL's rules |", "|---|---|---|",
                  f"| draws that accept rows as yes | {_pct(g['accept_claims'])} | {_pct(d['accept_claims'])} |",
                  f"| ... of which miss 90 % | {_pct(g['accept_miss_when_claiming'])} | "
                  f"{_pct(d['accept_miss_when_claiming'])} |",
                  f"| ... of which fall below 85 % | {_pct(g['accept_short_by_5_points'])} | "
                  f"{_pct(d['accept_short_by_5_points'])} |",
                  f"| precision of accepted rows, mean | {_pct(g['accept_mean_precision'])} | "
                  f"{_pct(d['accept_mean_precision'])} |",
                  f"| draws that dismiss rows as no | {_pct(g['dismiss_claims'])} | {_pct(d['dismiss_claims'])} |",
                  f"| ... of which keep under 90 % of the yeses | {_pct(g['dismiss_miss_when_claiming'])} | "
                  f"{_pct(d['dismiss_miss_when_claiming'])} |",
                  f"| ... of which keep under 85 % | {_pct(g['dismiss_short_by_5_points'])} | "
                  f"{_pct(d['dismiss_short_by_5_points'])} |",
                  f"| recall kept, mean | {_pct(g['dismiss_mean_recall'])} | {_pct(d['dismiss_mean_recall'])} |",
                  f"| count interval above the count | {_pct(g['count_too_high'])} | {_pct(d['count_too_high'])} |",
                  f"| count interval below the count | {_pct(g['count_too_low'])} | {_pct(d['count_too_low'])} |",
                  f"| no count interval | {_pct(g['count_none'])} | {_pct(d['count_none'])} |",
                  "",
                  "pgdocket's count intervals by method (all draws): " + ", ".join(
                      f"{m} {_pct(c)} of {g['draws_by_method'][str(m)]:,} draws"
                      for m, c in sorted(g["cover_by_method"].items(), key=str)) + ".",
                  "",
                  f"pgdocket certified no precision threshold in {g['never_certified']['cells']} cells "
                  f"({json.dumps(g['never_certified']['by_domain'])}); the most common yes among them is "
                  f"{_pct(g['never_certified']['max_yes_share'])}. It certified one in some draw of "
                  f"{g['certified_somewhere']['cells']} cells, the rarest yes among them "
                  f"{_pct(g['certified_somewhere']['min_yes_share'])}.", ""]
    if examined:
        lines += ["### pgdocket's count intervals where they fell shortest",
                  "",
                  "The ten cells with the lowest coverage among those whose every draw used the normal interval, on "
                  "the same draws:", "",
                  "| cell | yes | rows where answer and label disagree | of them false yes | disagreements "
                  "in 200 labels (min / median / max) | cover, below median | cover, at or above | too high / "
                  "too low |", "|---|---|---|---|---|---|---|---|"]
        for name, e in examined.items():
            ld = e["labelled_disagreements"]
            lines.append(f"| {name} | {_pct(e['yes'])} | {_pct(e['disagree'])} | {_pct(e['disagree_false_yes'], 0)} | "
                         f"{ld['min']} / {ld['median']} / {ld['max']} | {_pct(e['cover_below_median'])} | "
                         f"{_pct(e['cover_at_or_above_median'])} | {e['misses']['too high']} / "
                         f"{e['misses']['too low']} |")
    lines += ["", "## Data", "", f"- Sources: {json.dumps(notes['sources'])}",
              f"- Refused decisions, left out: {json.dumps(notes['refused'])}",
              f"- Decisions without a label under the reference, left out: {json.dumps(notes['unlabelled'])}", ""]
    return "\n".join(lines)


CSV_COLS = ["domain", "atom", "decider", "family", "ref", "rows", "yes", "draws", "achievable_accept",
            "achievable_dismiss"] + [f"{s}_{k}" for s in SYSTEMS for k in
                                     ("acc_claims", "acc_miss", "acc_rows", "dis_claims", "dis_miss", "dis_rows",
                                      "covered", "none", "width", "acc_short", "acc_prec", "dis_short", "dis_rec",
                                      "too_high", "too_low")]
JSON_COLS = [f"{s}_{k}" for s in SYSTEMS for k in ("methods", "covered_by")]


def examine_count(cell, draws=DRAWS):
    """Why `estimate`'s interval falls short in a cell, from the same draws as the study (same seeds). Returns:
    - the share of rows where the decider's answer (P(yes) ≥ 0.5) and the label disagree;
    - how many of those disagreements say yes wrongly;
    - per draw, the disagreements among the 200 labels and whether the interval held, summarised by whether the
      draw's disagreements fell below or at least at the cell's median."""
    _fast()
    p, y = cell["p"], cell["y"]
    f = (p >= 0.5).astype(int)
    n, yes, base = len(p), int(y.sum()), _seed(cell)
    per = []
    for i in range(draws):
        idx = np.random.default_rng([base, i, 0]).choice(n, size=N_LABELS, replace=False)
        lo, hi, method = pg_count(p, y, idx)
        hit = lo is not None and lo - 1e-9 * n <= yes <= hi + 1e-9 * n
        side = None if hit or lo is None else ("too high" if lo > yes else "too low")
        per.append((int((f[idx] != y[idx]).sum()), hit, side, method))
    d = sorted(x[0] for x in per)
    med = d[len(d) // 2]
    few, many = [x for x in per if x[0] < med], [x for x in per if x[0] >= med]
    return {"rows": n, "yes": yes / n, "disagree": float((f != y).mean()),
            "disagree_false_yes": float(((f == 1) & (y == 0)).sum() / max(1, (f != y).sum())),
            "labelled_disagreements": {"min": d[0], "median": med, "max": d[-1]},
            "cover_below_median": _mean(x[1] for x in few) if few else None,
            "cover_at_or_above_median": _mean(x[1] for x in many),
            "misses": {s: sum(x[2] == s for x in per) for s in ("too high", "too low")},
            "methods": {m: sum(x[3] == m for x in per) for m in {x[3] for x in per}}}


def run(data=DATA, draws=DRAWS, workers=None, check=False, out=OUT):
    """`--check` loads and checks the data and counts the cells, comparing nothing. Otherwise it runs every cell,
    writes report.md, cells.csv and summary.json, and returns the report's path."""
    t0 = time.time()
    cells, notes = build(data)
    if check:
        count = {}
        for c in cells:
            k = f"{c['domain']}/{c['ref']}"
            count[k] = count.get(k, 0) + 1
        return {"cells": len(cells), "by domain and reference": count, "notes": notes,
                "rows": {"min": min(len(c["p"]) for c in cells), "max": max(len(c["p"]) for c in cells)}}
    if len(cells) != CELLS:
        print(f"note: {len(cells)} cells, not the {CELLS} the issue counted; the per-cell test keeps 0.05 / {CELLS}")
    rows = []
    with ProcessPoolExecutor(max_workers=workers or os.cpu_count(), initializer=_fast) as ex:
        for i, row in enumerate(ex.map(run_cell, cells, [draws] * len(cells), chunksize=1), 1):
            rows.append(row)
            if i % 20 == 0 or i == len(cells):
                print(f"{i}/{len(cells)} cells, {(time.time() - t0) / 60:.1f} min", flush=True)
    verdict = rule(rows)
    # added after the results: the cells whose intervals fell significantly short, and the normal-interval cells
    # closest to them, examined on the same draws
    failing = set(verdict["pgdocket"]["counts"]["cells_significantly_below"])
    normal = [r for r in rows if r["pg_methods"].get("normal", 0) == r["draws"]]
    lowest = sorted(normal, key=lambda r: r["pg_covered"])[:10]
    by_name = {_name(c): c for c in cells}
    names = [_name(r) for r in lowest] + sorted(failing - {_name(r) for r in lowest})
    examined = {name: examine_count(by_name[name], draws) for name in names}
    diag = diagnostics(rows)
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/cells.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLS + JSON_COLS)
        for r in rows:
            w.writerow([r[k] for k in CSV_COLS] + [json.dumps(r[k], default=str) for k in JSON_COLS])
    summary = {"commit": COMMIT, "draws": draws, "labels": N_LABELS, "target": TARGET, "alpha": ALPHA,
               "verdict": verdict, "notes": notes, "diagnostics": diag, "examined": examined,
               "breakdown": {by: breakdown(rows, by) for by in ("domain", "family", "ref")}}
    with open(f"{out}/summary.json", "w") as f:
        json.dump(summary, f, indent=1, default=float)
    with open(f"{out}/report.md", "w") as f:
        f.write(report(rows, notes, verdict, time.time() - t0, diag, examined))
    return out


def diagnostics(rows):
    """Added after the results, to read them; the rule doesn't use them.
    - Per system: how often a claim misses, by how much, and how precise accepted rows are when it claims.
    - For count intervals: on which side the misses fall.
    - For pgdocket: coverage by interval method, and the cells where it never certified a threshold."""
    out = {}
    for s in SYSTEMS:
        acc_claims = sum(r[f"{s}_acc_claims"] for r in rows)
        dis_claims = sum(r[f"{s}_dis_claims"] for r in rows)
        draws = sum(r["draws"] for r in rows)
        out[s] = {
            "accept_claims": acc_claims / draws, "dismiss_claims": dis_claims / draws,
            "accept_miss_when_claiming": sum(r[f"{s}_acc_miss"] for r in rows) / max(1, acc_claims),
            "accept_short_by_5_points": sum(r[f"{s}_acc_short"] for r in rows) / max(1, acc_claims),
            "accept_mean_precision": sum(r[f"{s}_acc_prec"] for r in rows) / max(1, acc_claims),
            "dismiss_miss_when_claiming": sum(r[f"{s}_dis_miss"] for r in rows) / max(1, dis_claims),
            "dismiss_short_by_5_points": sum(r[f"{s}_dis_short"] for r in rows) / max(1, dis_claims),
            "dismiss_mean_recall": sum(r[f"{s}_dis_rec"] for r in rows) / max(1, dis_claims),
            "count_too_high": sum(r[f"{s}_too_high"] for r in rows) / draws,
            "count_too_low": sum(r[f"{s}_too_low"] for r in rows) / draws,
            "count_none": sum(r[f"{s}_none"] for r in rows) / draws,
            "cover_by_method": {m: sum(r[f"{s}_covered_by"].get(m, 0) for r in rows)
                                / sum(r[f"{s}_methods"].get(m, 0) for r in rows)
                                for m in {m for r in rows for m in r[f"{s}_covered_by"]}},
            "draws_by_method": {str(m): sum(r[f"{s}_methods"].get(m, 0) for r in rows)
                                for m in {m for r in rows for m in r[f"{s}_methods"]}},
        }
    never = [r for r in rows if r["pg_acc_claims"] == 0]
    out["pg"]["never_certified"] = {"cells": len(never),
                                    "by_domain": {d: sum(r["domain"] == d for r in never) for d in DOMAINS},
                                    "max_yes_share": max((r["yes"] / r["rows"] for r in never), default=None)}
    claimed = [r for r in rows if r["pg_acc_claims"] > 0]
    out["pg"]["certified_somewhere"] = {"cells": len(claimed),
                                        "min_yes_share": min((r["yes"] / r["rows"] for r in claimed), default=None)}
    return out
