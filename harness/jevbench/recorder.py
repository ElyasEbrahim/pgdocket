"""Record a decision model's answers once, replay them offline: a /v1/systemone server for demos and reproducible runs

Point pgdocket at it (`--backend http://recorder:8090/v1/systemone`) and every request goes through it:
- record: a request not yet recorded is forwarded to the upstream API and its answer stored. One already recorded is
  answered from the store and costs nothing.
- replay: only recorded answers are served. Anything else gets 404, so a demo never calls out by surprise.

Answers are keyed by a SHA-256 of the request body (the model, the rows' text and the question), canonicalised so key
order doesn't matter, and by occurrence: the second time a run sends the same request (a re-ask, as `compare` and the
drift checks make on purpose) is recorded and replayed as the second answer, not the first. Counting restarts with
the server, or on POST /reset. Replay past the last recorded occurrence serves the last one. Only keys and answers are
stored, never the request, so the store holds no row text. A replayed run gets exactly the recorded answers in order.

TypeSafe's key goes only to TypeSafe: with another upstream (a local model, a test server) it is never sent. Recording
stops at `max_usd`, counted from the answers' input tokens at jev-1.13's list price.
"""
import hashlib
import http.client
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

UPSTREAM = "https://api.typesafe.ai/v1/systemone"
USD_PER_INPUT_TOKEN = 0.042 / 1_000_000


def request_key(body):
    """The SHA-256 of a request body, canonicalised (sorted keys, no spaces)."""
    data = json.loads(body)
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode()).hexdigest()


def is_typesafe(url):
    host = (urlsplit(url).hostname or "").lower()
    return host == "typesafe.ai" or host.endswith(".typesafe.ai")


class Store:
    """Recorded answers in a JSON-lines file: {"key": ..., "n": occurrence, "answer": ...} per line, appended."""

    def __init__(self, path):
        self.path, self.lock, self.answers = path, threading.Lock(), {}
        if os.path.exists(path):
            with open(path) as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        self.answers.setdefault(r["key"], {})[int(r.get("n", 1))] = r["answer"]

    def get(self, key, n):
        return self.answers.get(key, {}).get(n)

    def last(self, key):
        got = self.answers.get(key)
        return got[max(got)] if got else None

    def put(self, key, n, answer):
        with self.lock:
            if n in self.answers.get(key, {}):
                return
            self.answers.setdefault(key, {})[n] = answer
            with open(self.path, "a") as f:
                f.write(json.dumps({"key": key, "n": n, "answer": answer}, separators=(",", ":")) + "\n")

    def __len__(self):
        return sum(len(v) for v in self.answers.values())


class Recorder:
    def __init__(self, store, mode="replay", upstream=UPSTREAM, api_key=None, max_usd=0.25, timeout=60.0):
        if mode not in ("record", "replay"):
            raise ValueError("mode is record or replay")
        self.store, self.mode, self.upstream, self.max_usd, self.timeout = store, mode, upstream, max_usd, timeout
        self.api_key = api_key if is_typesafe(upstream) else None      # never to anyone else
        if mode == "record" and is_typesafe(upstream) and not api_key:
            raise ValueError("record mode against TypeSafe needs TYPESAFE_API_KEY")
        self.tokens, self.forwarded, self.lock, self.seen = 0, 0, threading.Lock(), {}

    @property
    def spent(self):
        return self.tokens * USD_PER_INPUT_TOKEN

    def handle(self, body):
        """(status, JSON-able answer) for one request body."""
        try:
            key = request_key(body)
        except (ValueError, UnicodeDecodeError):
            return 400, {"error": "the request body is not JSON"}
        with self.lock:
            n = self.seen[key] = self.seen.get(key, 0) + 1          # this request's occurrence in the run
        hit = self.store.get(key, n)
        if hit is not None:
            return 200, hit
        if self.mode == "replay":
            last = self.store.last(key)
            if last is not None:
                return 200, last
            return 404, {"error": "not recorded: run this request once with the recorder in record mode"}
        if self.spent >= self.max_usd:
            return 402, {"error": f"recording stopped at ${self.spent:.4f}: the cap is ${self.max_usd}"}
        status, answer = self._forward(body)
        if status == 200:
            self.store.put(key, n, answer)
            with self.lock:
                self.forwarded += 1
                self.tokens += int((answer.get("usage") or {}).get("input_tokens", 0))
        return status, answer

    def _forward(self, body):
        u = urlsplit(self.upstream)
        cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        conn = cls(u.hostname, u.port, timeout=self.timeout)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        try:
            conn.request("POST", u.path or "/", body=body, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
        except (OSError, http.client.HTTPException) as e:
            return 502, {"error": f"upstream unreachable: {type(e).__name__}"}
        finally:
            conn.close()
        try:
            return resp.status, json.loads(raw)
        except ValueError:
            return 502, {"error": f"upstream answered {resp.status} without JSON"}


def make_server(recorder, host="0.0.0.0", port=8090):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, data):
            out = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def do_POST(self):
            if self.path.rstrip("/") == "/reset":                 # a new run: occurrences count from 1 again
                with recorder.lock:
                    recorder.seen.clear()
                return self._send(200, {"reset": True})
            if not self.path.rstrip("/").endswith("/v1/systemone"):
                return self._send(404, {"error": "only POST /v1/systemone"})
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self._send(*recorder.handle(body))

        def do_GET(self):
            if self.path.rstrip("/") != "/health":
                return self._send(404, {"error": "GET /health only"})
            self._send(200, {"mode": recorder.mode, "recorded": len(recorder.store),
                             "forwarded": recorder.forwarded, "usd": round(recorder.spent, 6)})

        def log_message(self, fmt, *args):           # quiet: requests carry no secrets, but logs aren't needed
            pass

    return ThreadingHTTPServer((host, port), Handler)


def serve(store_path, mode, port=8090, upstream=UPSTREAM, max_usd=0.25):
    rec = Recorder(Store(store_path), mode, upstream, os.environ.get("TYPESAFE_API_KEY"), max_usd)
    srv = make_server(rec, port=port)
    print(f"recorder: {mode} mode on :{port}, {len(rec.store):,} answers in {store_path}"
          + (f", recording capped at ${max_usd}" if mode == "record" else ""), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print(f"recorder: forwarded {rec.forwarded:,} requests, ${rec.spent:.4f}", flush=True)
