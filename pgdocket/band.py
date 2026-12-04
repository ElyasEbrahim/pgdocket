"""Labels drawn within the top band of a yes/no decision's scores (#53).

With labels drawn at random, `calibrate` certifies a threshold only where at least 58 labelled rows are accepted, twice
the 29 a 90 % target needs at α = 0.05. With 200 labels that is the top 30 % of rows. So an answer on a few percent of
rows never gets one: in #51, none in 200 of the 269 cells of DecideSQL's decisions, every question answered yes on 13 %
of rows or fewer.

Labels drawn at random within the band of the rows the model scores highest are a random sample of every part of the
band above a threshold. So `precision_threshold`'s guarantee holds unchanged for thresholds inside it.

The band is set from the scores alone, before any label: the top K rows of the active version by P(yes), with
K = max(N, the rows the model answers yes), and every row tied with the K-th included.

Why this band. #53 compared K = max(N, c × the yes rows) for c = 1, 2 and 4, by a rule fixed beforehand. With 200 labels
and c = 1, on the 200 cells where labels at random certified nothing:
- a threshold was certified in 42 % of draws;
- it accepted 1.95 % of rows, 60 % of what any threshold could;
- misses averaged 0.10 %.

Which labels count:
- Rows already labelled at random lie in the band as random samples of it, so they count as band labels too, and a draw
  skips them.
- Other labels (stratified, manual, ...) are not random samples of the band. Their rows stay in the draw, and a row
  drawn keeps its kind and is recorded as in the band as well.
"""
import re

DRAWN = re.compile(r"^in band: v(\d+) ≥ (\S+)$")


def cut(scores, n):
    """The band's cut from every judged row's P(yes): the K-th highest, K = max(n, the rows scored 0.5 or more), at most
    every row. None without rows."""
    s = sorted((float(x) for x in scores if x is not None), reverse=True)
    if not s:
        return None
    return s[min(len(s), max(n, sum(x >= 0.5 for x in s))) - 1]


def drawn(version, c):
    """How a CSV row drawn in a band says so, in its `drawn` column."""
    return f"in band: v{version} ≥ {c!r}"


def parse(text):
    """(version, cut) from a `drawn` column written by `drawn`, or None."""
    m = DRAWN.match((text or "").strip())
    return (int(m.group(1)), float(m.group(2))) if m else None


def current(conn, d):
    """The cut of the active version's band: the one its latest band label was drawn in, or None."""
    row = conn.execute("SELECT band_cut FROM docket.label WHERE decision_id = %s AND band_version = %s "
                       "ORDER BY labeled_at DESC LIMIT 1", (d["id"], d["version"])).fetchone()
    return None if row is None else float(row[0])


def draw(conn, d, n, seed="1"):
    """Rows of the active version's band, in the order a draw takes them: at random (by md5 of the key and the seed),
    leaving out rows already labelled at random or drawn in this band, which count anyway. The first draw for a version
    sets the band from n; later ones continue it, so labels drawn in rounds stay one random sample of one band.
    Returns the cut, how many rows the band holds, whether it continues an earlier draw, and the keys in order; the
    caller takes the first n it can label."""
    if d["spec"]["kind"] != "noul":
        raise SystemExit("--band draws within the top band of a yes/no decision's scores; this decision is a choice")
    scores = [r[0] for r in conn.execute(
        "SELECT j.score FROM docket.current c JOIN docket.judgment j ON j.id = c.judgment_id "
        "WHERE c.decision_id = %s AND c.version = %s AND j.score IS NOT NULL", (d["id"], d["version"]))]
    earlier = current(conn, d)
    c = earlier if earlier is not None else cut(scores, n)
    if c is None:
        raise SystemExit("no judged rows yet: run the worker before drawing labels within the band")
    keys = [r[0] for r in conn.execute(
        """SELECT c.row_key FROM docket.current c JOIN docket.judgment j ON j.id = c.judgment_id
           WHERE c.decision_id = %(d)s AND c.version = %(v)s AND j.score >= %(cut)s
             AND NOT EXISTS (SELECT 1 FROM docket.label l WHERE l.decision_id = %(d)s AND l.row_key = c.row_key
                               AND (l.sampling IN ('random', 'all') OR (l.band_version = %(v)s AND l.band_cut = %(cut)s)))
           ORDER BY md5(c.row_key || ':band:' || %(seed)s)""",
        {"d": d["id"], "v": d["version"], "cut": c, "seed": str(seed)})]
    return c, sum(x >= c for x in scores), earlier is not None, keys
