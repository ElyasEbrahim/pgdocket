"""`pgdocket board`, without a database: what it renders, what it leaves out, and how it serves."""
import http.client
import json
import re
import threading
from datetime import datetime, timedelta, timezone

from pgdocket import board as B

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
CAL = {"alpha": 0.05, "n_labels": 200, "sampling": ["random"], "threshold": 0.36, "threshold_on": "raw score",
       "precision_target": 0.9, "fitted_at": "2026-12-14T12:03:55+00:00", "observed_precision": 0.945,
       "per_answer": [{"answer": "testing", "right": 7, "auto": 11, "below_target": True},
                      {"answer": "node", "right": 74, "auto": 75, "below_target": False}]}


def _snap(**over):
    s = {"name": "triage", "source": "demo.k8s_live", "question": "Which SIG should handle this issue?",
         "kind": "choice", "active": 1, "model": "jev-1.14.0", "options": ["node", "testing"], "described": 2,
         "untrusted": False, "rows": {"total": 300, "judged": 300, "auto": 288, "pending": 0, "errors": 0},
         "guarantee": B._guarantee(CAL), "labels": {"random": 200}, "level": 0.95,
         "counts": [{"answer": "testing", "model": 8, "estimate": 9, "low": 6, "high": 16, "method": "betting",
                     "labels": 200, "labels_with": 6, "reliable": False},
                    {"answer": "node", "model": 104, "estimate": 109, "low": 92, "high": 125, "method": "normal",
                     "labels": 200, "labels_with": 78, "reliable": True}],
         "feed": [{"key": "137943", "answer": "node", "confidence": 0.93, "auto": True, "judged_at": NOW, "age": 1,
                   "check": None, "shown": None},
                  {"key": "137950", "answer": "testing", "confidence": 0.41, "auto": False, "judged_at": NOW,
                   "age": 40, "check": "flagged", "shown": None}],
         "shown": None, "shown_note": None,
         "versions": [{"version": 1, "status": "active", "model": "jev-1.14.0", "options": 2, "described": 2,
                       "created_at": NOW, "promoted_at": None, "calibrated": True, "verdict": None, "excess": None,
                       "excess_ci": None, "noise": None, "compared": None},
                      {"version": 2, "status": "shadow", "model": "jev-1.14.0", "options": 2, "described": 0,
                       "created_at": NOW, "promoted_at": None, "calibrated": False, "verdict": "no clear difference",
                       "excess": 0.025, "excess_ci": [0.005, 0.05], "noise": 0.005, "compared": 200}],
         "checks": {"data": {"at": NOW, "alarm": True, "version": 1, "parts": ["answer mix"]}},
         "audit": {"drawn": 40, "labelled": 40, "right": 38, "target": 0.9, "alarm": False}, "at": NOW}
    s.update(over)
    return s


def test_the_board_shows_the_guarantee_counts_feed_versions_and_checks():
    html = B.render_board(_snap())
    assert "96 %" in html and "288 of 300 judged rows" in html                 # 288 / 300 answered automatically
    assert "Precision ≥ 90 %" in html and "Certified on 200 labels drawn at random" in html
    assert "testing" in html and "below 90 % in the labels: 7 of 11 right" in html
    chart = html[html.index('<section class="card counts">'):html.index('<section class="card feed">')]
    assert chart.index(">node<") < chart.index(">testing<")                  # counts ranked by estimate
    assert "9*" in html and "Betting interval" in html                       # the rare answer is marked
    assert "no clear difference" in html and "2.5 % of answers changed beyond noise [0.5 %, 5.0 %]" in html
    assert "Rows: shifted" in html and "answer mix" in html and "Model" in html and "not checked" in html
    assert "Audit: no alarm" in html and "38 of 40 audited rows right: no evidence yet" in html
    assert "a person · flagged" in html and 'class=new' in html                # a row that just arrived


def test_nothing_measured_on_its_own_labels_is_shown():
    page = B.render_page(_snap(), "n0nce", 2, "/d/triage/partial", "/d/triage.json")
    assert "94.5" not in page and "observed" not in page.lower()
    assert "observed_precision" not in json.dumps(B._guarantee(CAL))


def test_text_from_rows_is_escaped_and_no_other_script_runs():
    evil = '<script>alert(1)</script><img src=x onerror=alert(2)>'
    s = _snap(question=evil, counts=[{"answer": evil, "model": 3, "estimate": 3, "low": 1, "high": 5,
                                      "method": "betting", "labels": 50, "labels_with": 2, "reliable": False}],
              feed=[{"key": evil, "answer": evil, "confidence": 0.5, "auto": False, "judged_at": NOW, "age": 3,
                     "check": None, "shown": evil}], shown="title")
    page = B.render_page(s, "n0nce", 2, "/d/triage/partial", "/d/triage.json")
    assert "<script>alert" not in page and "<img src=x" not in page and "onerror=alert" not in page.replace(
        "onerror=alert(2)&gt;", "")
    assert page.count("<script") == 1 and '<script nonce="n0nce">' in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_states_before_a_guarantee():
    assert "Not calibrated: every answer waits for a person" in B.render_board(_snap(guarantee=None))
    g = dict(B._guarantee(CAL), threshold=None, below=[])
    assert "No threshold reached precision ≥ 90 %" in B.render_board(_snap(guarantee=g))
    no_labels = [{"answer": "node", "model": 104, "estimate": None, "low": None, "high": None, "method": None,
                  "labels": 0, "labels_with": 0, "reliable": False}]
    html = B.render_board(_snap(counts=no_labels, labels={}))
    assert "No labels drawn at random yet" in html and 'class="est"' not in html and 'class="ci"' not in html
    assert "Waiting for decision triage" in B.render_board({"name": "triage", "missing": True})
    assert "Can't read the database" in B.render_board({"name": "triage", "error": "OperationalError: down"})


def test_the_guarantee_says_how_its_labels_were_drawn():
    g = B._guarantee(CAL)
    assert B._certified(g, {"random": 200, "audit": 40}) == "200 labels drawn at random"
    assert B._certified(dict(g, sampling=["random", "all"]), {"all": 300}) == "200 labels from a whole column"
    assert "picked by hand (--include-manual)" in B._certified(dict(g, sampling=["random", "all", "manual"]),
                                                               {"random": 150, "manual": 50})
    band = B._guarantee(dict(CAL, threshold_from="band", band={"cut": 0.8, "labels": 60, "yes": 52}))
    assert B._certified(band, {}) == "60 labels drawn at random within the top band of scores"
    queue = B._guarantee(dict(CAL, threshold_from="review", review_queue={"band_labelled": 120, "audit_labelled": 100}))
    assert B._certified(queue, {}).startswith("220 labels from the review queue")
    assert "Waiting for pgdocket" in B.render_board({"name": "triage", "missing": True, "not_installed": True})


def test_clean_ticks():
    assert B._nice(852) == (250, 1000) and B._nice(9) == (2.5, 10) and B._nice(0) == (0.25, 1)


def _get(port, path, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path)
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read().decode()


def test_server_routes_reads_only_and_shares_one_snapshot():
    calls = []

    def source(name):
        calls.append(name)
        if name != "triage":
            raise LookupError(name)
        return _snap()

    board = B.Board("unused", "triage", refresh=60, source=source)
    srv = B.make_server(board, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        status, headers, _ = _get(port, "/")
        assert status == 302 and headers["Location"] == "/d/triage"
        status, headers, page = _get(port, "/d/triage")
        nonce = re.search(r"script-src 'nonce-([^']+)'", headers["Content-Security-Policy"]).group(1)
        assert status == 200 and f'<script nonce="{nonce}">' in page and "default-src 'none'" in headers[
            "Content-Security-Policy"]
        status, headers, part = _get(port, "/d/triage/partial")
        assert status == 200 and "<script" not in part and headers["X-Updated"] == "12:00:00 UTC"
        status, _, body = _get(port, "/d/triage.json")
        assert status == 200 and json.loads(body)["rows"]["auto"] == 288
        assert calls == ["triage"]                                    # one snapshot, shared within the window
        status, _, part = _get(port, "/d/nothing/partial")
        assert status == 200 and "Waiting for decision nothing" in part    # the page keeps waiting for it
        assert _get(port, "/d/nothing.json")[0] == 404
        assert _get(port, "/d/Bad-Name")[0] == 404 and _get(port, "/etc/passwd")[0] == 404
        assert _get(port, "/d/triage", "POST")[0] == 405
    finally:
        srv.shutdown()


def test_a_database_error_is_shown_not_raised():
    def source(name):
        raise ConnectionError("could not connect to server")
    s = B.Board("unused", "triage", source=source).get("triage")
    assert s["error"].startswith("ConnectionError") and "Retrying" in B.render_board(s)


def test_ages_read_at_a_glance():
    assert [B._age(x) for x in (0.4, 12, 130, 7300, 200000)] == ["now", "12 s", "2 min", "2 h", "2 d"]
    assert B._when(NOW - timedelta(days=1)) == "13 Dec 12:00 UTC"
