"""`pgdocket board`: a read-only page that shows a decision as it runs

`pgdocket board NAME` serves a page on this machine with:
- the share of rows answered without a person, and the guarantee that allows it;
- each answer's count with its interval;
- the latest answers as they arrive;
- the versions and what comparing them found;
- the drift checks and the audit.

The page refreshes itself every few seconds.

It only reads.
- The connection runs with `default_transaction_read_only` and a statement timeout.
- One snapshot is computed at a time and shared by every viewer. It is refreshed no more often than twice the time it
  took, so a large table slows the page, not the database.
- It binds to 127.0.0.1 unless told otherwise. It has no login: anyone who can reach the port can read the decisions.

What it shows is what pgdocket guarantees, and nothing measured on the labels that chose the threshold. The
calibration's observed precision on its own labels is in-sample, so it is left out (#57).

Row text comes from whoever wrote the rows, possibly someone trying to steer the model. Every value is HTML-escaped,
and a Content-Security-Policy with a per-response nonce lets no other script run.
"""
import html
import json
import math
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

NAME = re.compile(r"^[a-z][a-z0-9_]{0,40}$")                    # docket.decision's own check on names
KEY_TYPE = re.compile(r"^[a-z][a-z0-9 _]*(\(\d+(,\d+)?\))?$")    # format_type() output keys are cast back to
PARTS = {"mix": "answer mix", "scores": "scores", "accuracy": "accuracy", "answers": "answers asked twice",
         "twice_scores": "scores asked twice"}
NEW_SECONDS = 6                                                 # a row this recent is marked as just arrived


# ------------------------------------------------------------------------------------------------ reading


class NotInstalled(LookupError):
    """The database has no docket schema yet."""


def connect(dsn):
    """A read-only connection. A snapshot is one REPEATABLE READ transaction, so its numbers agree with each other."""
    import psycopg
    conn = psycopg.connect(dsn, application_name="pgdocket-board",
                           options="-c default_transaction_read_only=on -c statement_timeout=15000")
    conn.isolation_level, conn.read_only = psycopg.IsolationLevel.REPEATABLE_READ, True
    return conn


def _source_ident(conn, source):
    """The decision's source table as a safely quoted identifier, looked up by the catalog, not spliced in."""
    from psycopg import sql
    row = conn.execute("SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                       "WHERE c.oid = to_regclass(%s)", (source,)).fetchone()
    return sql.Identifier(*row) if row else None


def snapshot(conn, name, latest=12, show=None, level=0.95):
    """Everything the board shows for decision `name`, read in one go. Raises LookupError for an unknown decision."""
    from psycopg import errors, sql
    if not NAME.match(name or ""):
        raise LookupError(name)
    try:
        d = conn.execute("SELECT id, source, key_column, key_type, active_version FROM docket.decision "
                         "WHERE name = %s", (name,)).fetchone()
    except (errors.UndefinedTable, errors.InvalidSchemaName):
        raise NotInstalled(name) from None
    if d is None:
        raise LookupError(name)
    did, source, key_col, key_type, active = d
    versions = []
    for v, st, spec, cal, cmp, created, promoted in conn.execute(
            "SELECT version, status, spec, calibration, comparison, created_at, promoted_at FROM docket.version "
            "WHERE decision_id = %s ORDER BY version", (did,)):
        versions.append({"version": v, "status": st, "model": spec.get("model"), "kind": spec.get("kind"),
                         "question": spec.get("question"), "options": spec.get("options") or [],
                         "untrusted": bool(spec.get("untrusted")), "calibration": cal, "comparison": cmp,
                         "created_at": created, "promoted_at": promoted})
    act = next(v for v in versions if v["version"] == active)
    view = sql.Identifier("v_" + name)
    judged, auto, pending, errs, total = conn.execute(sql.SQL(
        "SELECT count(*) FILTER (WHERE status = 'judged'), count(*) FILTER (WHERE status = 'judged' AND auto), "
        "count(*) FILTER (WHERE status = 'pending'), count(*) FILTER (WHERE status = 'error'), count(*) FROM docket.{}"
    ).format(view)).fetchone()

    feed, shown_note = [], None
    keys = [r[0] for r in conn.execute(
        "SELECT c.row_key FROM docket.current c JOIN docket.judgment j ON j.id = c.judgment_id "
        "WHERE c.decision_id = %s AND c.version = %s ORDER BY j.judged_at DESC, j.id DESC LIMIT %s",
        (did, active, latest))]
    if keys:
        match = (sql.SQL("v.key = ANY(%s::{}[])").format(sql.SQL(key_type)) if KEY_TYPE.match(key_type)
                 else sql.SQL("v.key::text = ANY(%s)"))
        src = _source_ident(conn, source) if show else None
        extra, join = sql.SQL(""), sql.SQL("")
        if show and src is not None:
            extra = sql.SQL(", left(s.{}::text, 160)").format(sql.Identifier(show))
            join = sql.SQL(" JOIN {} s ON s.{} = v.key").format(src, sql.Identifier(key_col))
        q = sql.SQL("SELECT v.key::text, v.answer, v.confidence, v.auto, v.judged_at, v.erase_check{} "
                    "FROM docket.{} v{} WHERE {} ORDER BY v.judged_at DESC").format(extra, view, join, match)
        try:
            with conn.transaction():                            # a savepoint: the snapshot goes on without the column
                rows = conn.execute(q, (keys,)).fetchall()
        except errors.UndefinedColumn:
            shown_note = f"no column {show} in {source}"
            q = sql.SQL("SELECT v.key::text, v.answer, v.confidence, v.auto, v.judged_at, v.erase_check "
                        "FROM docket.{} v WHERE {} ORDER BY v.judged_at DESC").format(view, match)
            rows = conn.execute(q, (keys,)).fetchall()
        now = conn.execute("SELECT now()").fetchone()[0]
        for r in rows:
            feed.append({"key": r[0], "answer": r[1], "confidence": r[2], "auto": r[3], "judged_at": r[4],
                         "age": (now - r[4]).total_seconds() if r[4] else None, "check": r[5],
                         "shown": r[6] if len(r) > 6 else None})

    labels = dict(conn.execute("SELECT sampling, count(*) FROM docket.label WHERE decision_id = %s GROUP BY sampling",
                               (did,)).fetchall())
    counts = []
    if labels.get("random"):
        cur = conn.execute("SELECT * FROM docket.estimate(%s, NULL, NULL, %s, %s)", (name, level, ["random"]))
        cols = [c.name for c in cur.description]
        for r in cur.fetchall():
            e = dict(zip(cols, r))
            counts.append({"answer": e["answer"], "model": e["model_count"], "estimate": e["estimate"],
                           "low": e["ci_low"], "high": e["ci_high"], "method": e.get("method") or "normal",
                           "labels": e["labels"], "labels_with": e["labels_with"], "reliable": e["reliable"]})
    else:                                               # no random labels: what the model says, with no error bars
        for a, n in conn.execute(sql.SQL("SELECT answer, count(*) FROM docket.{} WHERE status = 'judged' "
                                         "GROUP BY answer").format(view)).fetchall():
            counts.append({"answer": a, "model": n, "estimate": None, "low": None, "high": None, "method": None,
                           "labels": 0, "labels_with": 0, "reliable": False})

    checks = {}
    for kind, at, alarm, version, result in conn.execute(
            "SELECT DISTINCT ON (kind) kind, checked_at, alarm, version, result FROM docket.drift_check "
            "WHERE decision_id = %s ORDER BY kind, checked_at DESC", (did,)):
        checks[kind] = {"at": at, "alarm": alarm, "version": version, "days": (result or {}).get("window_days"),
                        "parts": [PARTS.get(p, p) for p, x in (result or {}).items()
                                  if isinstance(x, dict) and x.get("alarm")]}

    return {"name": name, "source": source, "question": act["question"], "kind": act["kind"], "active": active,
            "model": act["model"], "options": [o.get("name") for o in act["options"]],
            "described": sum(bool(o.get("description")) for o in act["options"]), "untrusted": act["untrusted"],
            "rows": {"total": total, "judged": judged, "auto": auto, "pending": pending, "errors": errs},
            "guarantee": _guarantee(act["calibration"]), "labels": labels, "level": level,
            "counts": counts, "feed": feed, "shown": show, "shown_note": shown_note,
            "versions": [_version(v) for v in versions], "checks": checks, "audit": _audit(conn, name, act),
            "at": datetime.now(timezone.utc)}


def _guarantee(cal):
    """What the active calibration promises. The in-sample observed precision is deliberately not carried."""
    if not cal:
        return None
    per = cal.get("per_answer") or []
    return {"target": cal.get("precision_target"), "alpha": cal.get("alpha"), "n_labels": cal.get("n_labels"),
            "sampling": cal.get("sampling"), "threshold": cal.get("threshold"), "threshold_on": cal.get("threshold_on"),
            "mode": cal.get("mode") or "overall", "fitted_at": cal.get("fitted_at"),
            "below": [{"answer": p["answer"], "right": p.get("right"), "auto": p.get("auto")}
                      for p in per if p.get("below_target")],
            "threshold_from": cal.get("threshold_from"), "band": cal.get("band"), "review_queue": cal.get("review_queue"),
            "review": sorted(cal.get("review") or []), "harden": bool(cal.get("harden")),
            "recall_target": cal.get("recall_target"), "recall_threshold": cal.get("recall_threshold"),
            "ece_raw": cal.get("ece_raw"), "ece_calibrated": cal.get("ece_calibrated")}


def _version(v):
    c = v["comparison"] or {}
    return {"version": v["version"], "status": v["status"], "model": v["model"], "options": len(v["options"]),
            "described": sum(bool(o.get("description")) for o in v["options"]), "created_at": v["created_at"],
            "promoted_at": v["promoted_at"], "calibrated": bool(v["calibration"]),
            "verdict": c.get("verdict"), "excess": c.get("excess"), "excess_ci": c.get("excess_ci"),
            "noise": c.get("noise"), "compared": c.get("n")}


def _audit(conn, name, act):
    """The audit of `auto` rows under the active calibration, if any were drawn: its anytime-valid test, read only."""
    cal = act["calibration"]
    if not cal or not cal.get("fitted_at"):
        return None
    from . import audit as A
    from . import metrics as M
    _, rows = A.fetch(conn, name)
    if not rows:
        return None
    x = [float(r["right"]) for r in rows if r["labelled"]]
    target = cal.get("precision_target")
    alarm = bool(x) and bool(max(M.eprocess_below(x, target)) >= 1 / A.ALPHA)
    return {"drawn": len(rows), "labelled": len(x), "right": int(sum(x)), "target": target, "alarm": alarm}


# ------------------------------------------------------------------------------------------------ rendering

E = html.escape


def _pct(x, digits=0):
    return "–" if x is None else f"{100 * x:.{digits}f} %"


def _n(x):
    return "–" if x is None else f"{x:,.0f}"


def _age(s):
    if s is None:
        return ""
    s = max(0, s)
    return "now" if s < 2 else f"{s:.0f} s" if s < 60 else f"{s / 60:.0f} min" if s < 3600 else \
        f"{s / 3600:.0f} h" if s < 86400 else f"{s / 86400:.0f} d"


def _when(t):
    if t is None:
        return "–"
    if isinstance(t, str):
        try:
            t = datetime.fromisoformat(t)
        except ValueError:
            return E(t)
    t = t.astimezone(timezone.utc)
    return f"{t.day} {t:%b %H:%M} UTC"


def _clock(t):
    return "–" if t is None else f"{t.astimezone(timezone.utc):%H:%M:%S} UTC"


def _nice(top):
    """Tick step and axis end for 0..top: 4–5 clean ticks."""
    top = max(top, 1.0)
    raw = top / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    return step, step * math.ceil(top / step)


ICON = {"good": '<svg class="ico good" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7"/>'
                '<path d="M4.6 8.3l2.2 2.2 4.6-4.8"/></svg>',
        "critical": '<svg class="ico critical" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.5l7 12.5H1z"/>'
                    '<path class="mark" d="M8 6v4M8 11.9v.2"/></svg>',
        "warning": '<svg class="ico warning" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.5l7 12.5H1z"/>'
                   '<path class="mark" d="M8 6v4M8 11.9v.2"/></svg>',
        "none": '<svg class="ico none" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6"/></svg>'}


def _status(kind, label, detail=""):
    return (f'<li class="st st-{kind}">{ICON[kind]}<span><b>{E(label)}</b>'
            + (f' <span class="muted">{E(detail)}</span>' if detail else "") + "</span></li>")


def render_board(s):
    """The board's content for snapshot `s`: everything that refreshes."""
    if s.get("not_installed"):
        return ('<section class="card wide empty"><h2>Waiting for pgdocket</h2><p class="muted">This database has no '
                'docket schema yet. This page keeps looking: install it with <code>pgdocket install</code>.</p></section>')
    if s.get("missing"):
        return (f'<section class="card wide empty"><h2>Waiting for decision {E(s["name"])}</h2><p class="muted">'
                f'There is no decision named <code>{E(s["name"])}</code> yet. This page keeps looking: create it with '
                f'<code>pgdocket create {E(s["name"])} …</code>.</p></section>')
    if s.get("error"):
        return (f'<section class="card wide empty"><h2>Can\'t read the database</h2><p class="muted">{E(s["error"])}'
                f'. Retrying.</p></section>')
    return _hero(s) + _counts(s) + '<div class="side">' + _versions(s) + _checks(s) + "</div>" + _feed(s)


def _certified(g, labels):
    """The labels that certified the threshold, in words: how they were drawn is what the guarantee rests on."""
    if g.get("threshold_from") == "review":                         # calibrate --with-review (#55)
        q = g.get("review_queue") or {}
        return (f'{q.get("band_labelled", 0) + q.get("audit_labelled", 0):,} labels from the review queue: the band '
                f'below the cut, and an audit of the rows above it')
    if g.get("threshold_from") == "band":                           # label --band (#53)
        return f'{(g.get("band") or {}).get("labels", 0):,} labels drawn at random within the top band of scores'
    words = {"random": "drawn at random", "all": "from a whole column", "manual": "picked by hand (--include-manual)"}
    used = [k for k in (g.get("sampling") or []) if labels.get(k)] or ["random"]
    return f'{g.get("n_labels") or 0:,} labels ' + " or ".join(words.get(k, k) for k in used)


def _hero(s):
    r, g = s["rows"], s["guarantee"]
    judged, auto = r["judged"], r["auto"]
    share = auto / judged if judged else None
    person = judged - auto
    w = 300
    a_w = 0 if not judged else round(w * auto / judged)
    gap = 2 if 0 < a_w < w else 0
    seg = (f'<svg class="seg" viewBox="0 0 {w} 8" preserveAspectRatio="none" role="img" '
           f'aria-label="{auto:,} answered automatically, {person:,} sent to a person">'
           + (f'<rect class="s-auto" x="0" y="0" width="{a_w}" height="8" rx="4"/>' if a_w else "")
           + (f'<rect class="s-person" x="{a_w + gap}" y="0" width="{w - a_w - gap}" height="8" rx="4"/>'
              if a_w < w else "") + "</svg>")
    out = ['<section class="card hero"><h2>Answered without a person</h2>',
           f'<div class="figure">{_pct(share)}</div>',
           f'<p class="figsub">{auto:,} of {judged:,} judged rows</p>', seg,
           f'<ul class="legend"><li><i class="key k-auto"></i>automatic <b>{auto:,}</b></li>'
           f'<li><i class="key k-person"></i>to a person <b>{person:,}</b></li></ul>']
    if g is None:
        out.append('<p class="guarantee">Not calibrated: every answer waits for a person.</p><p class="muted">'
                   f'Label a random sample (<code>pgdocket label {E(s["name"])} --sample 200 …</code>), then '
                   f'<code>pgdocket calibrate {E(s["name"])}</code>.</p>')
    else:
        conf = f'{100 * (1 - g["alpha"]):.0f} %' if g.get("alpha") is not None else "95 %"
        n = g.get("n_labels") or 0
        if g["mode"] != "per answer" and g.get("threshold") is None:
            out.append(f'<p class="guarantee">No threshold reached precision ≥ {_pct(g["target"])} at {conf} '
                       f'confidence with these {n:,} labels: every answer waits for a person.</p>')
        else:
            how = ("each answer on its own threshold" if g["mode"] == "per answer"
                   else f'cut {g["threshold"]:.2f} on the model\'s score')
            out.append(f'<p class="guarantee"><b>Precision ≥ {_pct(g["target"])}</b> on the automatic rows, '
                       f'at {conf} confidence.</p>'
                       f'<p class="muted">Certified on {E(_certified(g, s["labels"]))} · {E(how)} · fitted '
                       f'{_when(g.get("fitted_at"))}</p>')
        if g.get("recall_threshold") is not None:
            out.append(f'<p class="muted">Rows below {g["recall_threshold"]:.2f} are answered "no" automatically, '
                       f'keeping ≥ {_pct(g.get("recall_target"))} of the real yeses.</p>')
        flags = [_status("warning", b["answer"], f'below {_pct(g["target"])} in the labels: '
                         f'{b["right"]} of {b["auto"]} right · send to a person') for b in g["below"]]
        flags += [_status("none", a, "kept for review") for a in g["review"]]
        if g["harden"]:
            flags.append(_status("good", "--harden on", "rows one paragraph decides stay with a person"))
        if flags:
            out.append('<ul class="flags">' + "".join(flags) + "</ul>")
    out.append("</section>")
    return "".join(out)


def _counts(s):
    rows = [c for c in s["counts"] if c["answer"] is not None]
    have = any(c["estimate"] is not None for c in rows)
    rows.sort(key=lambda c: -(c["estimate"] if c["estimate"] is not None else c["model"] or 0))
    judged = s["rows"]["judged"]
    lab = s["labels"].get("random", 0)
    lvl = f'{100 * s["level"]:.0f} %'
    out = ['<section class="card counts"><h2>How many rows truly have each answer</h2>',
           (f'<p class="sub">Among {judged:,} judged rows. {lvl} intervals from {lab:,} labels drawn at random, '
            f'corrected with the model\'s answers.</p>' if have else
            f'<p class="sub">No labels drawn at random yet: these are the model\'s own counts, with no error '
            f'bars.</p>')]
    if not rows:
        out.append('<p class="muted">Nothing judged yet.</p></section>')
        return "".join(out)
    out.append('<ul class="legend">'
               + ('<li><svg class="lk" viewBox="0 0 24 12" aria-hidden="true"><line class="ci" x1="3" y1="6" x2="21" '
                  'y2="6"/><circle class="est" cx="12" cy="6" r="4.5"/></svg>estimate, with its ' + lvl + ' interval</li>'
                  if have else "")
               + '<li><svg class="lk" viewBox="0 0 12 12" aria-hidden="true"><circle class="model" cx="6" cy="6" '
                 'r="4"/></svg>what the model says</li></ul>')
    top = max([c["high"] or 0 for c in rows] + [c["model"] or 0 for c in rows] + [c["estimate"] or 0 for c in rows])
    step, end = _nice(top)
    W, L, X0, X1, VR, RH, T = 640, 132, 142, 560, 632, 30, 6
    H = T + RH * len(rows) + 26
    x = lambda v: X0 + (X1 - X0) * (v / end if end else 0)
    svg = [f'<div class="chartwrap"><svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Each answer\'s count: estimate with '
           f'its interval, and the model\'s own count. The table below has every value.">']
    t = 0.0
    while t <= end + 1e-9:                                          # recessive solid hairline grid, clean ticks
        svg.append(f'<line class="grid" x1="{x(t):.1f}" y1="{T}" x2="{x(t):.1f}" y2="{T + RH * len(rows)}"/>'
                   f'<text class="tick" x="{x(t):.1f}" y="{H - 8}" text-anchor="middle">{t:,.0f}</text>')
        t += step
    svg.append(f'<line class="axis" x1="{X0}" y1="{T + RH * len(rows)}" x2="{X1}" y2="{T + RH * len(rows)}"/>')
    for i, c in enumerate(rows):
        y0, cy = T + RH * i, T + RH * i + RH / 2
        betting = c["method"] == "betting"
        tip = {"name": c["answer"], "model": _n(c["model"]),
               "est": _n(c["estimate"]), "lo": _n(c["low"]), "hi": _n(c["high"]),
               "labels": f'{c["labels_with"] or 0} of {c["labels"] or 0} labels' if c["labels"] else "",
               "method": ("betting interval: few labels, valid but wider" if betting
                          else "usual interval" if c["estimate"] is not None else "no labels: no interval")}
        data = " ".join(f'data-{k}="{E(str(v))}"' for k, v in tip.items())
        aria = (f'{c["answer"]}: estimate {_n(c["estimate"])}, interval {_n(c["low"])} to {_n(c["high"])}, '
                f'the model says {_n(c["model"])}' if c["estimate"] is not None
                else f'{c["answer"]}: the model says {_n(c["model"])}')
        svg.append(f'<g class="hit" tabindex="0" aria-label="{E(aria)}" {data}>'
                   f'<rect class="hitbox" x="0" y="{y0}" width="{W}" height="{RH}"/>'
                   f'<text class="lab" x="{L}" y="{cy + 4.5:.1f}" text-anchor="end">{E(c["answer"])}</text>')
        if c["low"] is not None and c["high"] is not None:
            svg.append(f'<line class="ci" x1="{x(c["low"]):.1f}" y1="{cy}" x2="{x(c["high"]):.1f}" y2="{cy}"/>')
        if c["model"] is not None:
            svg.append(f'<circle class="model" cx="{x(c["model"]):.1f}" cy="{cy}" r="4.5"/>')
        if c["estimate"] is not None:
            svg.append(f'<circle class="est" cx="{x(c["estimate"]):.1f}" cy="{cy}" r="5.5"/>')
        val = c["estimate"] if c["estimate"] is not None else c["model"]
        svg.append(f'<text class="val" x="{VR}" y="{cy + 4.5:.1f}" text-anchor="end">{_n(val)}'
                   f'{"*" if betting else ""}</text></g>')
    svg.append("</svg></div>")
    out.append("".join(svg))
    if any(c["method"] == "betting" for c in rows):
        out.append('<p class="foot">* Betting interval: fewer than 10 labelled rows with or without the answer, or '
                   'fewer than 5 where the model and the label disagree. Valid at any number of labels, and wider.</p>')
    out.append('<details><summary>Table</summary><table class="num"><thead><tr><th>answer</th><th>model says</th>'
               f'<th>estimate</th><th>{lvl} interval</th><th>labels with it</th><th>method</th></tr></thead><tbody>'
               + "".join(f'<tr><td>{E(c["answer"])}</td><td>{_n(c["model"])}</td><td>{_n(c["estimate"])}</td>'
                         f'<td>{_n(c["low"])} – {_n(c["high"])}</td><td>{c["labels_with"] or 0} of {c["labels"] or 0}</td>'
                         f'<td>{E(c["method"] or "–")}</td></tr>' for c in rows)
               + "</tbody></table></details></section>")
    return "".join(out)


def _feed(s):
    rows, show = s["feed"], s["shown"] if s["shown"] and not s["shown_note"] else None
    out = ['<section class="card feed"><h2>Latest answers</h2>']
    if not rows:
        out.append('<p class="muted">No answers yet. New and changed rows are answered as they arrive.</p>')
    else:
        out.append('<table class="num feedt"><thead><tr><th>age</th><th>key</th>'
                   + (f'<th class="txt">{E(show)}</th>' if show else "")
                   + '<th class="ans">answer</th><th>confidence</th><th class="by">decided by</th></tr></thead><tbody>')
        for r in rows:
            new = r["age"] is not None and r["age"] < NEW_SECONDS
            if r["check"] == "flagged":
                by = f'{ICON["warning"]}<span>a person · flagged</span>'
            elif r["auto"]:
                by = '<i class="key k-auto"></i><span>automatic</span>'
            else:
                by = '<i class="key k-person"></i><span>a person</span>'
            conf = "–" if r["confidence"] is None else f'{r["confidence"]:.2f}'
            out.append(f'<tr{" class=new" if new else ""}><td>{_age(r["age"])}</td><td>{E(r["key"])}</td>'
                       + (f'<td class="txt">{E(r["shown"] or "")}</td>' if show else "")
                       + f'<td class="ans">{E(r["answer"] or "–")}</td><td>{conf}</td><td class="by">{by}</td></tr>')
        out.append("</tbody></table>")
    r = s["rows"]
    out.append(f'<p class="muted">{r["pending"]:,} waiting · {r["errors"]:,} failed · {r["total"]:,} rows in '
               f'{E(s["source"])}' + (f' · {E(s["shown_note"])}' if s["shown_note"] else "") + "</p></section>")
    return "".join(out)


def _versions(s):
    out = ['<section class="card versions"><h2>Versions</h2><ul class="vers">']
    for v in reversed(s["versions"]):
        opts = f'{v["options"]} options' + (f', {v["described"]} described' if v["described"] else "")
        line = f'<li class="v-{E(v["status"])}"><span class="vbadge">v{v["version"]}</span><div>' \
               f'<b>{E(v["status"])}</b> <span class="muted">· {E(v["model"] or "")} · {opts}</span>'
        if v["status"] == "shadow":
            if v["verdict"]:
                ci = v["excess_ci"] or [None, None]
                line += (f'<p>Compared on {v["compared"] or "–"} rows: <b>{E(v["verdict"])}</b>. '
                         f'{_pct(v["excess"], 1)} of answers changed beyond noise '
                         f'[{_pct(ci[0], 1)}, {_pct(ci[1], 1)}].</p>')
            else:
                line += f'<p class="muted">Not compared yet: <code>pgdocket compare {E(s["name"])} {v["version"]}</code></p>'
        elif v["status"] == "active":
            line += f'<p class="muted">Answering since {_when(v["promoted_at"] or v["created_at"])}</p>'
        out.append(line + "</div></li>")
    out.append("</ul></section>")
    return "".join(out)


def _checks(s):
    items = []
    for kind, label in (("data", "Rows"), ("model", "Model")):
        c = s["checks"].get(kind)
        if c is None:
            items.append(_status("none", label, f'not checked · pgdocket drift {s["name"]}'
                                 + (" --model" if kind == "model" else "")))
        elif c["alarm"]:
            items.append(_status("critical", f"{label}: shifted", ", ".join(c["parts"]) + f' · {_when(c["at"])}'))
        else:
            items.append(_status("good", f"{label}: no shift", (f'the last {c["days"]:g} days against the rows before · '
                                                                if c.get("days") else "") + f'checked {_when(c["at"])}'))
    a = s["audit"]
    if a is None:
        items.append(_status("none", "Audit", f'no automatic rows audited · pgdocket audit {s["name"]} --draw 20'))
    elif a["alarm"]:
        items.append(_status("critical", "Audit: precision fell", f'below {_pct(a["target"])} · '
                             f'{a["right"]} of {a["labelled"]} audited rows right'))
    elif a["labelled"]:
        items.append(_status("good", "Audit: no alarm", f'{a["right"]} of {a["labelled"]} audited rows right: no '
                             f'evidence yet that precision fell below {_pct(a["target"])}'))
    else:
        items.append(_status("none", "Audit", f'{a["drawn"]} rows drawn, waiting for labels'))
    return '<section class="card checks"><h2>Checks</h2><ul class="status">' + "".join(items) + "</ul></section>"


CSS = """
:root{color-scheme:light;--page:#F3F3EF;--surface:#FCFCFA;--ink:#17202A;--ink-2:#4B5563;--ink-3:#6B7280;
--hair:rgba(23,32,42,.10);--grid:#E6E6E1;--axis:#C4C7CC;--series-1:#1F5FAF;--deemph:#8A929C;
--wash:rgba(31,95,175,.10);--good:#0AAC23;--warning:#FBB315;--critical:#DC3C3D}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){color-scheme:dark;--page:#121417;
--surface:#1B1E22;--ink:#E8EAED;--ink-2:#A3ABB5;--ink-3:#8A929C;--hair:rgba(255,255,255,.10);--grid:#2C3036;
--axis:#474B52;--series-1:#5B9BE6;--deemph:#666E78;--wash:rgba(91,155,230,.16)}}
:root[data-theme="dark"]{color-scheme:dark;--page:#121417;--surface:#1B1E22;--ink:#E8EAED;--ink-2:#A3ABB5;
--ink-3:#8A929C;--hair:rgba(255,255,255,.10);--grid:#2C3036;--axis:#474B52;--series-1:#5B9BE6;--deemph:#666E78;
--wash:rgba(91,155,230,.16)}
html{font-size:clamp(14px,.55vw + 8px,19px)}
body{margin:0;background:var(--page);color:var(--ink);font:1rem/1.45 system-ui,-apple-system,"Segoe UI",Roboto,
"Helvetica Neue",sans-serif;padding:1.25rem clamp(1rem,2.5vw,2.5rem) 2rem}
header{display:flex;flex-wrap:wrap;gap:.5rem 2rem;align-items:flex-end;justify-content:space-between;
margin:0 0 1.1rem}
h1{font-size:1.75rem;line-height:1.15;margin:0;font-weight:650;letter-spacing:-.01em}
.q{margin:.25rem 0 0;color:var(--ink-2);font-size:1.1rem;max-width:60ch}
.meta{color:var(--ink-2);font-size:.92rem;display:flex;gap:.9rem;align-items:center;flex-wrap:wrap}
.live{display:inline-flex;gap:.4rem;align-items:center}
.live i{width:.6rem;height:.6rem;border-radius:50%;background:var(--good);display:inline-block}
.live[data-state="stale"] i{background:var(--warning)}
#board{display:grid;gap:1rem;grid-template-columns:minmax(16rem,1fr) minmax(22rem,1.7fr);
grid-template-areas:"hero counts" "side feed";align-items:start;transition:opacity .2s}
#board.stale{opacity:.55}
.card{background:var(--surface);border:1px solid var(--hair);border-radius:12px;padding:1.1rem 1.25rem;min-width:0}
.card.wide{grid-column:1/-1}
.hero{grid-area:hero}.counts{grid-area:counts}.feed{grid-area:feed;overflow-x:auto}.side{grid-area:side;display:grid;gap:1rem}
h2{font-size:1rem;font-weight:620;margin:0 0 .6rem;color:var(--ink)}
.sub,.muted,.foot{color:var(--ink-2)}.sub{margin:-.3rem 0 .6rem;font-size:.92rem}.foot{font-size:.82rem;margin:.4rem 0 0}
.muted{font-size:.9rem}
.figure{font-size:4rem;line-height:1;font-weight:650;letter-spacing:-.02em;margin:.2rem 0 .3rem}
.figsub{margin:0 0 .7rem;color:var(--ink-2)}
.seg{display:block;width:100%;height:8px;margin:0 0 .55rem}
.s-auto{fill:var(--series-1)}.s-person{fill:var(--deemph)}
.legend{list-style:none;padding:0;margin:.2rem 0 .7rem;display:flex;flex-wrap:wrap;gap:.3rem 1.2rem;
color:var(--ink-2);font-size:.9rem}
.legend li{display:inline-flex;align-items:center;gap:.45rem}.legend b{color:var(--ink);font-weight:600}
.key{display:inline-block;flex:none;width:.7rem;height:.7rem;border-radius:2px}
.k-auto{background:var(--series-1)}.k-person{background:var(--deemph)}
.lk{height:.8rem;width:auto;flex:none;overflow:visible}
.guarantee{font-size:1.05rem;margin:.6rem 0 .2rem}
.flags,.status{list-style:none;padding:0;margin:.7rem 0 0;display:grid;gap:.45rem}
.st{display:flex;gap:.55rem;align-items:flex-start;font-size:.95rem}
.ico{width:1.05rem;height:1.05rem;flex:none;margin-top:.12rem;fill:none;stroke-width:1.8;stroke-linecap:round;
stroke-linejoin:round}
.ico.good circle{fill:var(--good)}.ico.good path{stroke:#fff}
.ico.critical path{fill:var(--critical)}.ico.critical .mark{fill:none;stroke:#fff}
.ico.warning path{fill:var(--warning)}.ico.warning .mark{fill:none;stroke:#0b0b0b}
.ico.none circle{stroke:var(--ink-3)}
.chartwrap{overflow-x:auto}.chart{display:block;width:100%;min-width:40rem;height:auto;overflow:visible}
.chart text{font-family:inherit}
.grid{stroke:var(--grid);stroke-width:1}.axis{stroke:var(--axis);stroke-width:1}
.tick{fill:var(--ink-3);font-size:11px;font-variant-numeric:tabular-nums}
.lab{fill:var(--ink);font-size:13px}.val{fill:var(--ink);font-size:13px;font-weight:600;
font-variant-numeric:tabular-nums}
.ci{stroke:var(--series-1);stroke-width:2;stroke-linecap:round}
.est{fill:var(--series-1);stroke:var(--surface);stroke-width:2}
.model{fill:var(--surface);stroke:var(--deemph);stroke-width:2}
.hitbox{fill:transparent}
.hit:hover .hitbox,.hit:focus .hitbox{fill:var(--wash)}
.hit:focus{outline:none}.hit:focus-visible .hitbox{stroke:var(--series-1);stroke-width:1.5}
details{margin-top:.6rem}summary{cursor:pointer;color:var(--ink-2);font-size:.9rem}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th{font-weight:600;color:var(--ink-2);text-align:right;padding:.35rem .5rem;border-bottom:1px solid var(--axis);
white-space:nowrap}
td{padding:.38rem .5rem;border-bottom:1px solid var(--grid);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
table.num td{font-variant-numeric:tabular-nums}
.feedt .txt,.feedt .ans,.feedt th.txt{text-align:left}
.feedt .txt{white-space:normal;max-width:24rem;color:var(--ink-2)}
.feedt .by{text-align:left}.feedt .by>*{vertical-align:middle}.feedt .by span{margin-left:.4rem}
.feedt .by .ico{display:inline-block;margin:0}
tr.new td{animation:arrive 4s ease-out}
@keyframes arrive{from{background:var(--wash)}to{background:transparent}}
.vers{list-style:none;margin:0;padding:0;display:grid;gap:.75rem}
.vers li{display:flex;gap:.75rem;align-items:flex-start}.vers p{margin:.2rem 0 0;font-size:.92rem}
.vbadge{flex:none;font-weight:650;font-size:.85rem;border:1px solid var(--hair);border-radius:6px;padding:.1rem .45rem;
color:var(--ink-2)}
.v-active .vbadge{border-color:var(--series-1);color:var(--ink)}
.v-retired{opacity:.7}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.86em;background:var(--grid);
padding:.05rem .3rem;border-radius:4px}
footer{margin-top:1.2rem;color:var(--ink-3);font-size:.85rem}
footer a{color:var(--ink-2)}
#tip{position:fixed;z-index:9;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--hair);
border-radius:8px;padding:.5rem .65rem;box-shadow:0 6px 24px rgba(0,0,0,.14);font-size:.88rem;min-width:11rem}
#tip .v{font-size:1.15rem;font-weight:650;font-variant-numeric:tabular-nums}
#tip .row{display:flex;gap:.45rem;align-items:center;color:var(--ink-2)}
#tip .ln{width:.9rem;height:2px;background:var(--series-1);flex:none}
#tip .ln.m{background:var(--deemph)}
.index{display:grid;gap:1rem;grid-template-columns:repeat(auto-fill,minmax(18rem,1fr))}
.index a{color:inherit;text-decoration:none}.index .card:hover{border-color:var(--series-1)}
@media (max-width:900px){#board{grid-template-columns:1fr;grid-template-areas:"hero" "counts" "feed" "side"}}
@media (prefers-reduced-motion:reduce){tr.new td{animation:none}#board{transition:none}}
"""

JS = """
(() => {
  const board = document.getElementById('board');
  if (!board) return;
  const tip = document.getElementById('tip'), stamp = document.getElementById('stamp');
  const live = document.getElementById('live');
  const every = Math.max(1000, (+board.dataset.refresh || 2) * 1000), url = board.dataset.partial;
  let timer;
  const setLive = (ok) => {
    board.classList.toggle('stale', !ok);
    live.dataset.state = ok ? 'live' : 'stale';
    live.querySelector('span').textContent = ok ? 'live' : 'reconnecting';
  };
  async function tick() {
    if (!document.hidden) {
      try {
        const r = await fetch(url, {cache: 'no-store'});
        if (!r.ok) throw new Error(String(r.status));
        board.innerHTML = await r.text();
        stamp.textContent = r.headers.get('X-Updated') || '';
        setLive(true);
      } catch (e) { setLive(false); }
    }
    clearTimeout(timer); timer = setTimeout(tick, every);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) tick(); });
  timer = setTimeout(tick, every);
  const line = (cls, text) => {
    const row = document.createElement('div'); row.className = 'row';
    if (cls) { const k = document.createElement('i'); k.className = cls; row.appendChild(k); }
    const t = document.createElement('span'); t.textContent = text; row.appendChild(t); return row;
  };
  function show(el, x, y) {
    const d = el.dataset; tip.replaceChildren();
    const v = document.createElement('div'); v.className = 'v';
    v.textContent = d.est !== '–' ? d.est + '  (' + d.lo + ' – ' + d.hi + ')' : d.model; tip.appendChild(v);
    tip.appendChild(line(null, d.name));
    if (d.est !== '–') tip.appendChild(line('ln', 'estimate and interval'));
    tip.appendChild(line('ln m', 'the model says ' + d.model));
    if (d.labels) tip.appendChild(line(null, d.labels + ' have it'));
    tip.appendChild(line(null, d.method));
    tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(window.innerWidth - w - 8, x + 14) + 'px';
    tip.style.top = Math.max(8, y - h - 10) + 'px';
  }
  const hide = () => { tip.hidden = true; };
  board.addEventListener('pointermove', (e) => {
    const h = e.target.closest && e.target.closest('.hit');
    if (h) show(h, e.clientX, e.clientY); else hide();
  });
  board.addEventListener('pointerleave', hide);
  board.addEventListener('focusin', (e) => {
    const h = e.target.closest && e.target.closest('.hit');
    if (h) { const r = h.getBoundingClientRect(); show(h, r.left + r.width * 0.55, r.top); }
  });
  board.addEventListener('focusout', hide);
})();
"""


def render_page(s, nonce, refresh=2.0, partial_url="", json_url=""):
    """The whole page: header, the board's content, and the script that refreshes it."""
    name = E(s["name"])
    if s.get("missing") or s.get("error"):
        head = f'<h1>{name}</h1>'
        meta = ""
    else:
        head = f'<h1>{name}</h1><p class="q">“{E(s["question"] or "")}”</p>'
        meta = (f'<span>v{s["active"]} · {E(s["model"] or "")} · {len(s["options"])} options</span>'
                + ('<span>rows written by outsiders (--untrusted)</span>' if s.get("untrusted") else ""))
    stamp = _clock(s.get("at"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{name} · pgdocket board</title>
<style nonce="{nonce}">{CSS}</style></head><body>
<header><div>{head}</div><div class="meta">{meta}<span class="live" id="live" data-state="live"><i></i><span>live</span>
</span><span>updated <span id="stamp">{stamp}</span></span></div></header>
<main id="board" data-refresh="{refresh:g}" data-partial="{E(partial_url)}">{render_board(s)}</main>
<div id="tip" hidden></div>
<footer>Read-only. Refreshes every {refresh:g} s. The same data as JSON: <a href="{E(json_url)}">{E(json_url)}</a> ·
pgdocket board</footer>
<script nonce="{nonce}">{JS}</script></body></html>"""


def render_index(decisions, nonce):
    cards = "".join(
        f'<a href="/d/{E(d["name"])}"><section class="card"><h2>{E(d["name"])}</h2><p class="muted">{E(d["source"])} · '
        f'v{d["version"]}</p><p>{d["judged"]:,} judged · {d["queued"]:,} waiting · '
        f'{"calibrated" if d["calibrated"] else "not calibrated"}</p></section></a>' for d in decisions)
    body = cards or '<section class="card"><p class="muted">No decisions yet: <code>pgdocket create</code>.</p></section>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>pgdocket board</title>
<style nonce="{nonce}">{CSS}</style></head><body><header><div><h1>Decisions</h1></div></header>
<main class="index">{body}</main><footer>Read-only · pgdocket board</footer></body></html>"""


# ------------------------------------------------------------------------------------------------ serving


class Board:
    """Snapshots, cached and shared: one is computed at a time, and refreshed no more often than twice its cost."""

    def __init__(self, dsn, name=None, latest=12, show=None, refresh=2.0, level=0.95, source=None):
        self.dsn, self.name, self.latest, self.show, self.refresh, self.level = dsn, name, latest, show, refresh, level
        self.source = source or self._read                      # tests replace the database
        self.cache, self.lock = {}, threading.Lock()

    def _read(self, name):
        with connect(self.dsn) as conn:
            return snapshot(conn, name, self.latest, self.show, self.level)

    def get(self, name):
        with self.lock:
            hit = self.cache.get(name)
            if hit and time.monotonic() - hit[0] < max(self.refresh * 0.8, 2 * hit[2]):
                return hit[1]
            t0 = time.monotonic()
            try:
                s = self.source(name)
            except NotInstalled:
                s = {"name": name, "missing": True, "not_installed": True, "at": datetime.now(timezone.utc)}
            except LookupError:
                s = {"name": name, "missing": True, "at": datetime.now(timezone.utc)}
            except Exception as e:                              # the database is down or busy: say so, keep polling
                s = {"name": name, "error": f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}",
                     "at": datetime.now(timezone.utc)}
            self.cache[name] = (time.monotonic(), s, time.monotonic() - t0)
            while len(self.cache) > 64:                         # names nobody created don't pile up
                self.cache.pop(next(iter(self.cache)))
            return s

    def decisions(self):
        with connect(self.dsn) as conn:
            cur = conn.execute("SELECT name, source, version, judged, queued, calibrated FROM docket.status ORDER BY name")
            return [dict(zip([c.name for c in cur.description], r)) for r in cur.fetchall()]


def make_server(board, host="127.0.0.1", port=8077):
    route = re.compile(r"^/d/([a-z][a-z0-9_]{0,40})(/partial|\.json)?$")

    class Handler(BaseHTTPRequestHandler):
        server_version = "pgdocket-board"
        sys_version = ""

        def _send(self, status, body, ctype="text/html; charset=utf-8", nonce=None, extra=None, head=False):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            csp = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; connect-src 'self'"
            if nonce:
                csp += f"; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'"
            self.send_header("Content-Security-Policy", csp)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if not head:
                self.wfile.write(data)

        def _route(self, head):
            path = urlsplit(self.path).path
            if path == "/":
                if board.name:
                    self.send_response(302)
                    self.send_header("Location", f"/d/{board.name}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                nonce = secrets.token_urlsafe(16)
                try:
                    return self._send(200, render_index(board.decisions(), nonce), nonce=nonce, head=head)
                except Exception as e:
                    return self._send(503, f"can't read the database: {E(type(e).__name__)}", "text/plain; charset=utf-8",
                                      head=head)
            m = route.match(path)
            if not m:
                return self._send(404, "not found", "text/plain; charset=utf-8", head=head)
            name, part = m.group(1), m.group(2)
            s = board.get(name)
            stamp = {"X-Updated": _clock(s.get("at"))}
            if part == ".json":
                code = 404 if s.get("missing") else 503 if s.get("error") else 200
                return self._send(code, json.dumps(s, default=str, indent=1), "application/json", extra=stamp,
                                  head=head)
            if part == "/partial":
                return self._send(503 if s.get("error") else 200, render_board(s), extra=stamp, head=head)
            nonce = secrets.token_urlsafe(16)
            return self._send(200, render_page(s, nonce, board.refresh, f"/d/{name}/partial", f"/d/{name}.json"),
                              nonce=nonce, extra=stamp, head=head)

        def do_GET(self):
            self._route(False)

        def do_HEAD(self):
            self._route(True)

        def _not_allowed(self):
            self._send(405, "read-only", "text/plain; charset=utf-8", extra={"Allow": "GET, HEAD"})

        do_POST = do_PUT = do_DELETE = do_PATCH = _not_allowed

        def log_message(self, fmt, *args):
            pass

    return ThreadingHTTPServer((host, port), Handler)


def serve(dsn, name=None, host="127.0.0.1", port=8077, latest=12, show=None, refresh=2.0, log=print):
    board = Board(dsn, name, latest, show, refresh)
    srv = make_server(board, host, port)
    where = f"http://{'localhost' if host in ('0.0.0.0', '::') else host}:{srv.server_address[1]}"
    log(f"pgdocket board: {where}/" + (f"d/{name}" if name else "") + "  (read-only; Ctrl-C to stop)")
    if host not in ("127.0.0.1", "localhost", "::1"):
        log("note: the board has no login. Anyone who can reach this port can read the decisions.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
