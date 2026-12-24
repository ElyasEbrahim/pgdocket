"""The demo recorder: record once, replay exactly, no row text stored, a spending cap, the key only to TypeSafe."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from jevbench import recorder as R

ROW_TEXT = "SECRET-ROW-TEXT about a kubelet crash"


def _body(text=ROW_TEXT, question="Which SIG?"):
    return json.dumps({"model": "m", "state": {"rows": [{"body": text}], "condition": question},
                       "questions": {"r0": {"type": "noul", "instructions": "Does rows[0] satisfy it?"}}}).encode()


@pytest.fixture
def upstream():
    seen = {"hits": 0, "auth": []}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            seen["hits"] += 1
            seen["auth"].append(self.headers.get("Authorization"))
            out = json.dumps({"answers": {"r0": {"type": "noul", "noul": 0.25 + 0.5 * (seen["hits"] % 2)}},
                              "usage": {"input_tokens": 1000}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1/systemone", seen
    srv.shutdown()


def test_key_ignores_key_order():
    a = json.dumps({"model": "m", "state": {"x": 1, "y": 2}}).encode()
    b = json.dumps({"state": {"y": 2, "x": 1}, "model": "m"}).encode()
    assert R.request_key(a) == R.request_key(b) != R.request_key(_body())


def test_record_then_replay_exactly(tmp_path, upstream):
    url, seen = upstream
    store = tmp_path / "rec.jsonl"
    rec = R.Recorder(R.Store(str(store)), "record", url, api_key="k", max_usd=1.0)
    s1, a1 = rec.handle(_body())
    s2, a2 = rec.handle(_body())                    # a re-ask: recorded as the second occurrence
    assert s1 == s2 == 200 and seen["hits"] == 2 and a1 != a2
    assert rec.spent == pytest.approx(2000 * R.USD_PER_INPUT_TOKEN                 # no output count: guessed
                                      + 2 * R.OUTPUT_TOKENS_GUESS * R.USD_PER_OUTPUT_TOKEN)
    assert ROW_TEXT not in store.read_text()        # only keys and answers

    again = R.Recorder(R.Store(str(store)), "record", url, max_usd=1.0)    # a rerun in record mode: nothing paid
    assert again.handle(_body()) == (200, a1) and again.handle(_body()) == (200, a2) and seen["hits"] == 2

    replay = R.Recorder(R.Store(str(store)), "replay", url)
    assert [replay.handle(_body()) for _ in range(3)] == [(200, a1), (200, a2), (200, a2)]   # past the last: the last
    status, err = replay.handle(_body(text="another issue"))
    assert status == 404 and "not recorded" in err["error"] and seen["hits"] == 2


def test_cap_stops_recording(tmp_path, upstream):
    url, seen = upstream
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=2500 * R.USD_PER_INPUT_TOKEN)
    assert rec.handle(_body())[0] == 200
    status, err = rec.handle(_body(text="a second issue"))
    assert status == 402 and "cap" in err["error"] and seen["hits"] == 1


def test_key_goes_only_to_typesafe(tmp_path, upstream):
    url, seen = upstream
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, api_key="SECRET-KEY")
    rec.handle(_body())
    assert seen["auth"] == [None] and rec.api_key is None
    assert R.Recorder(R.Store(str(tmp_path / "r2.jsonl")), "record", R.UPSTREAM, api_key="k").api_key == "k"
    with pytest.raises(ValueError):
        R.Recorder(R.Store(str(tmp_path / "r3.jsonl")), "record", R.UPSTREAM, api_key=None)


def test_server_round_trip(tmp_path, upstream):
    import http.client
    url, seen = upstream
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url)
    srv = R.make_server(rec, host="127.0.0.1", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
        c.request("POST", "/v1/systemone", body=_body(), headers={"Content-Type": "application/json"})
        r = c.getresponse()
        assert r.status == 200 and "answers" in json.loads(r.read())
        c.request("GET", "/health")
        h = json.loads(c.getresponse().read())
        assert h["mode"] == "record" and h["recorded"] == 1 and h["forwarded"] == 1
        c.request("POST", "/reset", body=b"{}")
        assert json.loads(c.getresponse().read()) == {"reset": True} and rec.seen == {}
    finally:
        srv.shutdown()


def test_pgdocket_backend_talks_to_it(tmp_path, upstream):
    """pgdocket's own client, pointed at the recorder, gets the recorded answer and sends no key."""
    from pgdocket.backend import Backend
    url, seen = upstream
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url)
    srv = R.make_server(rec, host="127.0.0.1", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        b = Backend(f"http://127.0.0.1:{srv.server_address[1]}/v1/systemone", api_key="k", model="m")
        assert b.api_key is None and not b.paid
        first = b.judge([{"body": ROW_TEXT}], "noul", "Which SIG?")
        b2 = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "replay", url)          # replayed offline
        assert b2.handle(json.dumps({"model": "m", "state": {"rows": [{"body": ROW_TEXT}], "condition": "Which SIG?"},
                                     "questions": {"r0": __import__("pgdocket.backend", fromlist=["x"])
                                                   .build_question("noul", "Which SIG?", None, 0)}}).encode()
                         )[1]["answers"]["r0"] == first[0] and seen["hits"] == 1
    finally:
        srv.shutdown()


def _mbody(model, text=ROW_TEXT):
    return json.dumps({"model": model, "state": {"rows": [{"body": text}], "condition": "Which SIG?"},
                       "questions": {"r0": {"type": "noul", "instructions": "Does rows[0] satisfy it?"}}}).encode()


@pytest.fixture
def jev():
    """A stand-in for Jev that names a model in its answer (the one asked, or a fixed one) and reports both token counts."""
    seen = {"hits": 0, "models": [], "answer_as": None, "status": 200}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["hits"] += 1
            seen["models"].append(body["model"])
            out = json.dumps({"model": seen["answer_as"] or body["model"],
                              "answers": {"r0": {"type": "noul", "noul": 0.7}},
                              "usage": {"input_tokens": 800, "output_tokens": 250}}).encode()
            self.send_response(seen["status"])
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1/systemone", seen
    srv.shutdown()


def test_spend_counts_output_tokens_too(tmp_path, jev):
    url, seen = jev
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=1.0)
    assert rec.handle(_mbody("new"))[0] == 200
    assert rec.spent == pytest.approx(800 * R.USD_PER_INPUT_TOKEN + 250 * R.USD_PER_OUTPUT_TOKEN)


def test_only_the_named_models_are_called(tmp_path, jev):
    url, seen = jev
    store = R.Store(str(tmp_path / "rec.jsonl"))
    old = R.Recorder(store, "record", url, max_usd=1.0)
    _, kept = old.handle(_mbody("old"))                           # the old model's answer, recorded earlier
    rec = R.Recorder(store, "record", url, max_usd=1.0, record_models=["new"])
    assert rec.handle(_mbody("old")) == (200, kept)                # recorded: replayed
    status, err = rec.handle(_mbody("old", "an issue never recorded"))
    assert status == 404 and "may record" in err["error"]          # not recorded, not allowed: not sent
    assert rec.handle(_mbody("new"))[0] == 200
    assert seen["models"] == ["old", "new"]


def test_another_model_in_the_answer_stops_recording(tmp_path, jev):
    url, seen = jev
    seen["answer_as"] = "jev-latest"
    store_path = tmp_path / "rec.jsonl"
    rec = R.Recorder(R.Store(str(store_path)), "record", url, max_usd=1.0, record_models=["new"])
    status, err = rec.handle(_mbody("new"))
    assert status == 409 and "jev-latest" in err["error"] and len(rec.store) == 0
    assert rec.handle(_mbody("new", "another issue"))[0] == 409 and seen["hits"] == 1   # nothing more is sent
    assert not store_path.exists() or store_path.read_text() == ""
    assert rec.spent > 0                                           # the call was paid for, and counted


def test_the_cap_holds_with_calls_in_flight(tmp_path, jev):
    """Many calls at once: each reserves before it is sent, so together they cannot pass the cap."""
    import concurrent.futures as cf
    url, seen = jev
    one = 800 * R.USD_PER_INPUT_TOKEN + 250 * R.USD_PER_OUTPUT_TOKEN
    cap = 10 * one
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=cap)
    with cf.ThreadPoolExecutor(16) as ex:
        out = list(ex.map(lambda i: rec.handle(_mbody("new", f"issue {i}"))[0], range(60)))
    assert rec.spent <= cap and out.count(200) <= seen["hits"] and 402 in out     # a hit may fail on a busy socket
    assert rec.reserved == pytest.approx(0)


def test_a_failed_call_is_counted_at_its_reservation(tmp_path, jev):
    url, seen = jev
    seen["status"] = 500
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=1.0)
    status, _ = rec.handle(_mbody("new"))
    assert status == 500 and rec.spent > 0 and len(rec.store) == 0


def test_estimate_calls_nothing_and_counts(tmp_path, jev):
    url, seen = jev
    store = R.Store(str(tmp_path / "rec.jsonl"))
    R.Recorder(store, "record", url, max_usd=1.0).handle(_mbody("old"))
    hits = seen["hits"]
    est = R.Recorder(store, "estimate", url, record_models=["new"], stand_in="old")
    status, answer = est.handle(_mbody("new"))
    assert status == 200 and answer["answers"]["r0"]["noul"] == 0.7 and seen["hits"] == hits
    assert est.would == {"new": 1} and est.would_usd == pytest.approx(
        800 * R.USD_PER_INPUT_TOKEN + 250 * R.USD_PER_OUTPUT_TOKEN)
    assert est.handle(_mbody("new", "no stand-in for this"))[0] == 404 and est.missing == 1
    assert est.handle(_mbody("old"))[0] == 200 and est.would == {"new": 1}   # the old model: replayed, not counted
    with pytest.raises(ValueError):
        R.Recorder(store, "estimate", url)
    with pytest.raises(ValueError):
        R.Recorder(store, "record", url, max_usd=float("nan"))


@pytest.fixture
def odd():
    """An upstream that answers 200 with something that isn't an answer, or refuses with 429."""
    seen = {"hits": 0, "reply": b"[1, 2]", "status": 200}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            seen["hits"] += 1
            self.send_response(seen["status"])
            self.send_header("Content-Length", str(len(seen["reply"])))
            self.end_headers()
            self.wfile.write(seen["reply"])

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1/systemone", seen
    srv.shutdown()


def test_a_paid_answer_that_isnt_one_is_still_counted(tmp_path, odd):
    url, seen = odd
    for reply in (b"[1, 2]", b'{"model": "new", "usage": {"input_tokens": "n/a"}}'):
        seen["reply"] = reply
        rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=1.0)
        status, _ = rec.handle(_mbody("new"))
        assert rec.spent > 0 and rec.seen[R.request_key(_mbody("new"))] in (0, 1)
        if reply.startswith(b"["):
            assert status == 502 and len(rec.store) == 0


def test_refusals_and_unreachable_cost_nothing_and_stop_after_twenty(tmp_path, odd):
    url, seen = odd
    seen.update(status=429, reply=b'{"error": "slow down"}')
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=1.0)
    assert rec.handle(_mbody("new"))[0] == 429 and rec.spent == 0 and rec.seen[R.request_key(_mbody("new"))] == 0
    dead = R.Recorder(R.Store(str(tmp_path / "r2.jsonl")), "record", "http://127.0.0.1:9/v1/systemone", max_usd=1.0)
    out = [dead.handle(_mbody("new", f"issue {i}"))[0] for i in range(25)]
    assert dead.spent == 0 and out[:20] == [502] * 20 and set(out[20:]) == {409} and "20 failed" in dead.stopped


def test_missing_output_tokens_are_guessed(tmp_path, odd):
    url, seen = odd
    seen.update(status=200, reply=b'{"model": "new", "answers": {}, "usage": {"input_tokens": 800}}')
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=1.0)
    assert rec.handle(_mbody("new"))[0] == 200
    assert rec.spent == pytest.approx(800 * R.USD_PER_INPUT_TOKEN + R.OUTPUT_TOKENS_GUESS * R.USD_PER_OUTPUT_TOKEN)


def test_usage_that_cant_be_read_is_counted_at_the_reservation(tmp_path, odd):
    url, seen = odd
    for usage in (b'"x"', b"5", b'{"input_tokens": -10000000, "output_tokens": -5}'):
        seen.update(status=200, reply=b'{"model": "new", "answers": {}, "usage": ' + usage + b"}")
        rec = R.Recorder(R.Store(str(tmp_path / f"r{len(usage)}.jsonl")), "record", url, max_usd=1.0)
        assert rec.handle(_mbody("new"))[0] == 200 and rec.spent > 0
