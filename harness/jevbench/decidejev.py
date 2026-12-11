"""Jev on DecideSQL's texts and questions: a decider that #52 never saw (#58)

Every text that DecideSQL's deciders answered goes to Jev in one request with all of its domain's questions. That is how
DecideSQL asks its system-one deciders (`deciders.py`: the state is the text, and the questions are q0, q1, ... of type
noul). The questions are worded exactly as `data/questions.json` words them. Only keys and P(yes) are stored, never
the text.

Spending stops at `max_usd` (checked before each chunk of requests), at jev-1.13's list price.
"""
import csv
import gzip
import io
import json
import os
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

from pgdocket.backend import Backend, USD_PER_INPUT_TOKEN

from . import decidesql as D

OUT = "results/fair-replay/jev"
MODEL = "jev-1.14.0"
CHUNK = 400


def decided(root, domain):
    """{item_id: set of questions} that any of DecideSQL's deciders answered."""
    t = D._table(f"{root}/data/decisions/{domain}.parquet", ["item_id", "atom"])
    out = {}
    for i, a in zip(t["item_id"].to_pylist(), t["atom"].to_pylist()):
        out.setdefault(i, set()).add(a)
    return out


def texts(data, domain, wanted):
    """{item_id: text} for the wanted items, each checked against DecideSQL's key of the text where it has one."""
    root = f"{data}/repo"
    if domain == "vehicles":
        t = D._table(f"{root}/data/vehicles/complaint.parquet", ["cid", "narrative"])
        return {c: x for c, x in zip(t["cid"].to_pylist(), t["narrative"].to_pylist()) if c in wanted and x}
    items = {i: k for i, k in D._items(root, domain).items() if i in wanted}
    if domain == "movies":
        import csv as _csv
        _csv.field_size_limit(1 << 26)
        with zipfile.ZipFile(f"{data}/sources/movies/movie.zip") as z, \
                z.open("rotten_tomatoes_movie_reviews.csv") as raw:
            got = D.movie_reviews(_csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline="")), set(items))
        return {i: got[i][0] for i, k in items.items() if i in got and D.text_key(got[i][0]) == k}
    by_key = {k: i for i, k in items.items()}
    out = {}
    with open(f"{data}/sources/products/electronics_head250k.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            text = D.product_text(r.get("title"), r.get("text"))
            i = by_key.get(D.text_key(text))
            if i is not None and i not in out:
                out[i] = text
    return out


def _ask(backend, text, questions):
    body = {"model": backend.model, "state": text,
            "questions": {f"q{k}": {"type": "noul", "instructions": q} for k, q in enumerate(questions)}}
    data = backend._post(json.dumps(body).encode())
    answers = data.get("answers") or {}
    ps = []
    for k in range(len(questions)):
        a = answers.get(f"q{k}") or {}
        ps.append(float(a["noul"]) if "noul" in a else None)
    return ps, int((data.get("usage") or {}).get("input_tokens", 0))


def run(data=D.DATA, out=OUT, model=MODEL, max_usd=3.0, limit=None, log=print):
    key = os.environ.get("TYPESAFE_API_KEY")
    if not key:
        raise SystemExit("TYPESAFE_API_KEY is not set")
    backend = Backend("jev", api_key=key, model=model)
    questions = json.load(open(f"{data}/repo/data/questions.json"))
    os.makedirs(out, exist_ok=True)
    meta_path = os.path.join(out, "meta.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {"model": model, "domains": {}}
    spent = sum(d["usd"] for d in meta["domains"].values())
    for domain in D.DOMAINS:
        path = os.path.join(out, f"{domain}.csv.gz")
        if os.path.exists(path) and not limit:
            log(f"{domain}: done already")
            continue
        asked = decided(f"{data}/repo", domain)
        tx = texts(data, domain, set(asked))
        items = sorted(tx)[:limit] if limit else sorted(tx)
        qs = {i: sorted(a for a in asked[i] if a in questions[domain]) for i in items}
        log(f"{domain}: {len(items):,} texts of {len(asked):,} decided ({len(asked) - len(tx):,} without a text)")
        rows, tokens, refused, t0 = [], 0, 0, time.time()
        with ThreadPoolExecutor(backend.concurrency) as pool:
            for s in range(0, len(items), CHUNK):
                if spent + tokens * USD_PER_INPUT_TOKEN >= max_usd:
                    raise SystemExit(f"stopped at ${spent + tokens * USD_PER_INPUT_TOKEN:.2f}: the cap is ${max_usd}")
                part = items[s:s + CHUNK]
                res = list(pool.map(lambda i: _ask(backend, tx[i], [questions[domain][a] for a in qs[i]]), part))
                for i, (ps, tok) in zip(part, res):
                    tokens += tok
                    for a, p in zip(qs[i], ps):
                        refused += p is None
                        rows.append((i, a, "" if p is None else f"{p:.6g}"))
                log(f"  {min(s + CHUNK, len(items)):,}/{len(items):,} texts · ${tokens * USD_PER_INPUT_TOKEN:.3f}")
        usd = tokens * USD_PER_INPUT_TOKEN
        if limit:
            log(f"trial: {len(rows)} answers, {refused} missing, {tokens:,} tokens, ${usd:.4f}; nothing stored")
            return rows
        with gzip.open(path, "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["item_id", "atom", "p"])
            w.writerows(rows)
        meta["domains"][domain] = {"texts": len(items), "answers": len(rows), "missing": refused, "tokens": tokens,
                                   "usd": usd, "seconds": time.time() - t0}
        spent += usd
        json.dump(meta, open(meta_path, "w"), indent=2)
    return out


def load(out=OUT):
    """{(domain, question): {item_id: P(yes)}} from the stored answers."""
    got = {}
    for domain in D.DOMAINS:
        with gzip.open(os.path.join(out, f"{domain}.csv.gz"), "rt", newline="") as f:
            for r in csv.DictReader(f):
                if r["p"]:
                    got.setdefault((domain, r["atom"]), {})[int(r["item_id"])] = float(r["p"])
    return got
