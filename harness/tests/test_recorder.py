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
    assert rec.spent == pytest.approx(2000 * R.USD_PER_INPUT_TOKEN)
    assert ROW_TEXT not in store.read_text()        # only keys and answers

    again = R.Recorder(R.Store(str(store)), "record", url, max_usd=1.0)    # a rerun in record mode: nothing paid
    assert again.handle(_body()) == (200, a1) and again.handle(_body()) == (200, a2) and seen["hits"] == 2

    replay = R.Recorder(R.Store(str(store)), "replay", url)
    assert [replay.handle(_body()) for _ in range(3)] == [(200, a1), (200, a2), (200, a2)]   # past the last: the last
    status, err = replay.handle(_body(text="another issue"))
    assert status == 404 and "not recorded" in err["error"] and seen["hits"] == 2


def test_cap_stops_recording(tmp_path, upstream):
    url, seen = upstream
    rec = R.Recorder(R.Store(str(tmp_path / "rec.jsonl")), "record", url, max_usd=1000 * R.USD_PER_INPUT_TOKEN)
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
