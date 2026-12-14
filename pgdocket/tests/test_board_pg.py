"""The board against a real Postgres (set TEST_DATABASE_URL to a superuser connection).

It waits for pgdocket and for the decision, then reads a live decision: rows, the latest answers with a column of the
table, the guarantee, counts with intervals, a shadow version, a drift check and an audit. It can't write. As in the
ledger tests, the superuser only creates a throwaway database and an ordinary role that everything runs as.
"""
import json
import os
import threading
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

import pytest

psycopg = pytest.importorskip("psycopg")
from psycopg.conninfo import make_conninfo  # noqa: E402

from pgdocket import audit, board, drift, ledger  # noqa: E402
from pgdocket.tests.fakes import serve  # noqa: E402
from pgdocket.worker import Worker  # noqa: E402

BASE = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not BASE, reason="set TEST_DATABASE_URL to run integration tests")

TEAMS = ["billing", "technical", "sales"]
OPTIONS = [{"name": "billing", "description": "invoices and refunds"}, {"name": "technical"}, {"name": "sales"}]
N = 120


@pytest.fixture(scope="module")
def env():
    tag = uuid.uuid4().hex[:8]
    db, owner, pw = f"docket_board_{tag}", f"docket_board_owner_{tag}", "pw-" + tag
    with psycopg.connect(BASE, autocommit=True) as su:
        su.execute(f"CREATE ROLE {owner} LOGIN PASSWORD '{pw}' NOSUPERUSER NOCREATEDB NOCREATEROLE")
        su.execute(f"CREATE DATABASE {db} OWNER {owner}")
    dsn = make_conninfo(BASE, dbname=db, user=owner, password=pw)
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("CREATE SCHEMA shop")
        c.execute("CREATE TABLE shop.tickets (id int PRIMARY KEY, subject text, body text, team text, opened timestamptz)")
    url, shutdown = serve()
    yield {"dsn": dsn, "url": url}
    shutdown()
    with psycopg.connect(BASE, autocommit=True) as su:
        su.execute(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
        su.execute(f"DROP ROLE IF EXISTS {owner}")


def _get(dsn, **kw):
    return board.Board(dsn, "triage", **kw).get("triage")


def test_waits_for_pgdocket_then_for_the_decision(env):
    with board.connect(env["dsn"]) as c:
        with pytest.raises(board.NotInstalled):
            board.snapshot(c, "triage")
    s = _get(env["dsn"])
    assert s["missing"] and s["not_installed"] and "Waiting for pgdocket" in board.render_board(s)
    ledger.install(env["dsn"])
    s = _get(env["dsn"])
    assert s["missing"] and not s.get("not_installed")
    assert "Waiting for decision triage" in board.render_board(s)


def test_a_live_decision_before_any_labels(env):
    # The fake model answers the team the body starts with, at 0.9. The label disagrees on every 10th row. Half the
    # tickets were opened two weeks ago, half in the last two days (the drift check below dates rows by `opened`).
    now = datetime.now(timezone.utc)
    rows = [(i, f"ticket {i}", f"{TEAMS[i % 3]} question", TEAMS[(i + 1) % 3] if i % 10 == 0 else TEAMS[i % 3],
             now - timedelta(days=14 if i < N // 2 else 2, minutes=N - i)) for i in range(N)]
    with psycopg.connect(env["dsn"], autocommit=True) as c:
        with c.cursor() as cur:
            cur.executemany("INSERT INTO shop.tickets VALUES (%s, %s, %s, %s, %s)", rows)
    spec = {"kind": "choice", "question": "Which team should handle this ticket?", "options": OPTIONS,
            "backend": env["url"], "model": "fake", "batch_size": 20}
    ledger.create(env["dsn"], "triage", "shop.tickets", "id", ["subject", "body"], spec)
    s = _get(env["dsn"])
    assert s["rows"] == {"total": N, "judged": 0, "auto": 0, "pending": N, "errors": 0} and s["feed"] == []

    Worker(env["dsn"], poll=0.1, log=lambda *a: None).run(once=True)
    s = _get(env["dsn"], latest=5, show="subject")
    assert s["rows"] == {"total": N, "judged": N, "auto": 0, "pending": 0, "errors": 0}
    assert s["question"] == "Which team should handle this ticket?" and s["options"] == TEAMS and s["described"] == 1
    assert len(s["feed"]) == 5 and s["shown_note"] is None
    assert all(r["shown"].startswith("ticket ") and r["answer"] in TEAMS and r["age"] >= 0 for r in s["feed"])
    when = [r["judged_at"] for r in s["feed"]]
    assert when == sorted(when, reverse=True)                     # newest first
    assert s["guarantee"] is None and s["labels"] == {} and s["checks"] == {} and s["audit"] is None
    assert all(c["estimate"] is None for c in s["counts"]) and sum(c["model"] for c in s["counts"]) == N
    assert [v["status"] for v in s["versions"]] == ["active"]
    html = board.render_board(s)
    assert "Not calibrated" in html and "ticket " in html and "no error bars" in html


def test_a_missing_show_column_is_noted_not_fatal(env):
    s = _get(env["dsn"], show="nope")                             # the failed query rolls back to a savepoint
    assert "error" not in s and s["shown_note"] == "no column nope in shop.tickets"
    assert len(s["feed"]) == 12 and all(r["shown"] is None for r in s["feed"])
    assert "no column nope in shop.tickets" in board.render_board(s)


def test_calibrated_with_counts_a_shadow_version_a_drift_check_and_an_audit(env):
    assert ledger.import_labels(env["dsn"], "triage", column="team", sample=90) == 90
    cal = ledger.calibrate(env["dsn"], "triage", precision_target=0.75)   # 78 of 90 right at worst
    assert cal["threshold"] is not None
    ledger.revise(env["dsn"], "triage", question="Which team should answer this ticket?")
    with psycopg.connect(env["dsn"], autocommit=True) as c:
        _, check = drift.data_check(c, "triage", days=7, by="opened")
        _, keys, _ = audit.draw(c, "triage", 10)
        assert audit.label_from_column(c, "triage", keys, "team") == 10
    assert "note" not in check

    s = _get(env["dsn"])
    g = s["guarantee"]
    assert g["target"] == 0.75 and g["n_labels"] == cal["n_labels"] and g["sampling"] == cal["sampling"]
    assert g["threshold"] == cal["threshold"] and "observed_precision" not in g    # in-sample: never shown (#57)
    assert s["rows"]["auto"] > 0
    assert s["labels"] == {"random": 90, "audit": 10}
    est = {c["answer"]: c for c in s["counts"]}
    assert set(est) == set(TEAMS) and sum(c["model"] for c in est.values()) == N
    assert all(c["low"] <= c["estimate"] <= c["high"] and c["labels"] == 90 for c in est.values())
    assert [(v["version"], v["status"]) for v in s["versions"]] == [(1, "active"), (2, "shadow")]
    assert s["checks"]["data"]["alarm"] == check["alarm"] and "model" not in s["checks"]
    assert s["audit"]["drawn"] == 10 and s["audit"]["labelled"] == 10 and s["audit"]["alarm"] is False

    html = board.render_board(s)
    assert "Precision ≥ 75 %" in html and "Certified on 90 labels drawn at random" in html
    assert "pgdocket compare triage 2" in html                              # the shadow, not compared yet
    assert ("Rows: shifted" if check["alarm"] else "Rows: no shift") in html
    assert f'{s["audit"]["right"]} of 10 audited rows right' in html and "pgdocket drift triage --model" in html


def test_the_board_cannot_write(env):
    with board.connect(env["dsn"]) as c:
        assert c.execute("SHOW statement_timeout").fetchone()[0] == "15s"
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            c.execute("DELETE FROM docket.label")
    with psycopg.connect(env["dsn"]) as c:
        assert c.execute("SELECT count(*) FROM docket.label").fetchone()[0] == 100


def test_the_server_on_a_live_decision(env):
    srv = board.make_server(board.Board(env["dsn"], "triage", show="subject"), "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/") as r:              # redirected to the decision
            page = r.read().decode()
            assert r.url.endswith("/d/triage") and "Which team should handle this ticket?" in page
        with urllib.request.urlopen(base + "/d/triage.json") as r:
            s = json.loads(r.read())
            assert s["rows"]["judged"] == N and s["guarantee"]["target"] == 0.75 and len(s["feed"]) == 12
        with urllib.request.urlopen(base + "/d/triage/partial") as r:
            assert "Answered without a person" in r.read().decode()
        with urllib.request.urlopen(base + "/d/other") as r:
            assert "Waiting for decision other" in r.read().decode()
    finally:
        srv.shutdown()
        srv.server_close()
