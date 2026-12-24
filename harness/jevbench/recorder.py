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
stops at `max_usd`, counted from the answers' input and output tokens at the list price ($0.042 per million each). The
cap holds unless a single answer costs more than was reserved for it: each call reserves its likely cost before it is
sent (half again the dearest answer so far, and never less than an estimate from the request's size), and a call that
would pass the cap with everything in flight is not sent.

`record_models` limits what record mode may forward: a request for any other model is answered from the recording or
not at all. An answer that names another model than the request is not kept, and recording stops there.

`estimate` mode calls nothing. A request for a model in `record_models` that isn't recorded is answered with what
`stand_in` (another model, already recorded) answered to the same request, and counted, with the stand-in's tokens,
as a call that record mode would make. /health then gives the calls and cost of the stand-in's path. It is an estimate,
not a bound: the recorded model's own answers can lead to more calls or fewer (more accepted rows, more checks).

A failed call is counted at its reservation unless it cannot have been billed (no connection made, or a 401, 403 or
429 refusal); after 20 failures in a row recording stops. A failed call doesn't use up an occurrence, so the client's
retry is recorded as the same one.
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
USD_PER_OUTPUT_TOKEN = 0.042 / 1_000_000
OUTPUT_TOKENS_GUESS = 600            # Jev's answers run to about 250 output tokens; reserved generously
INPUT_TOKENS_BASE = 1000             # Jev bills about 520 tokens + 0.28 a character; reserved as 1,000 + 0.5 a byte
MAX_FAILURES_IN_A_ROW = 20           # then recording stops: an outage shouldn't eat the cap in retries


def _model(body):
    try:
        return json.loads(body).get("model")
    except (ValueError, UnicodeDecodeError, AttributeError):
        return None


def _cost(answer, missing=None):
    """What an answer cost by its usage; `missing` (the call's reservation) when it reports no input tokens."""
    u = answer.get("usage") if isinstance(answer, dict) else None
    u = u if isinstance(u, dict) else {}
    tin = u.get("input_tokens")
    if not (isinstance(tin, (int, float)) and tin > 0) and missing is not None:
        return missing                                 # no usable count: the reservation stands
    out = u.get("output_tokens")
    return max(0, int(u.get("input_tokens") or 0)) * USD_PER_INPUT_TOKEN \
        + max(0, int(out) if out is not None else OUTPUT_TOKENS_GUESS) * USD_PER_OUTPUT_TOKEN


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
    def __init__(self, store, mode="replay", upstream=UPSTREAM, api_key=None, max_usd=0.25, timeout=45.0,
                 record_models=None, stand_in=None):
        if mode not in ("record", "replay", "estimate"):
            raise ValueError("mode is record, replay or estimate")
        if not (max_usd >= 0) or max_usd == float("inf"):
            raise ValueError("max_usd must be a finite number, 0 or more")
        if mode == "estimate" and not (stand_in and record_models):
            raise ValueError("estimate mode needs record_models and a stand_in model that is recorded")
        self.store, self.mode, self.upstream, self.max_usd, self.timeout = store, mode, upstream, max_usd, timeout
        self.record_models = set(record_models) if record_models else None
        self.stand_in = stand_in
        self.api_key = api_key if is_typesafe(upstream) else None      # never to anyone else
        if mode == "record" and is_typesafe(upstream) and not api_key:
            raise ValueError("record mode against TypeSafe needs TYPESAFE_API_KEY")
        self.usd, self.reserved, self.dearest, self.stopped, self.failures = 0.0, 0.0, 0.0, None, 0
        self.forwarded, self.refused, self.lock, self.seen = 0, 0, threading.Lock(), {}
        self.would, self.would_usd, self.missing = {}, 0.0, 0        # estimate mode

    @property
    def spent(self):
        return self.usd

    def _reserve(self, body):
        """The cost to hold back for one call: never less than an estimate from its size, nor than the dearest so far."""
        guess = (INPUT_TOKENS_BASE + len(body) / 2) * USD_PER_INPUT_TOKEN + OUTPUT_TOKENS_GUESS * USD_PER_OUTPUT_TOKEN
        return max(guess, 1.5 * self.dearest)

    def _stand_in_answer(self, body, n):
        try:
            data = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            return None
        data["model"] = self.stand_in
        key = request_key(json.dumps(data).encode())
        return self.store.get(key, n) or self.store.last(key)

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
        model = _model(body)
        may_record = self.mode in ("record", "estimate") and (self.record_models is None or model in self.record_models)
        if not may_record:
            last = self.store.last(key)
            if last is not None:
                return 200, last
            why = ("not recorded: run this request once with the recorder in record mode" if self.mode == "replay"
                   else f"not recorded, and {model!r} is not a model this run may record")
            return 404, {"error": why}
        if self.mode == "estimate":
            stand = self._stand_in_answer(body, n)
            with self.lock:
                if stand is None:
                    self.missing += 1
                else:
                    self.would[model] = self.would.get(model, 0) + 1
                    self.would_usd += _cost(stand)
            if stand is None:
                return 404, {"error": f"estimate: {self.stand_in} has no recorded answer to stand in with"}
            return 200, stand
        with self.lock:
            if self.stopped:
                return 409, {"error": self.stopped}
            hold = self._reserve(body)
            if self.usd + self.reserved + hold > self.max_usd:
                self.refused += 1
                return 402, {"error": f"recording stopped at ${self.usd:.4f}: the next call could pass the cap of "
                                      f"${self.max_usd}"}
            self.reserved += hold
        try:
            status, answer, reached = self._forward(body)
        except Exception as e:                                     # whatever went wrong, count it as paid
            status, answer, reached = 502, {"error": f"recorder failed: {type(e).__name__}"}, True
        with self.lock:
            self.reserved -= hold
            ok = status == 200 and isinstance(answer, dict)
            if not ok:
                refused = status in (401, 403, 429) and isinstance(answer, dict)
                if reached and not refused:
                    self.usd += hold                               # it may have been billed
                self.seen[key] = max(0, self.seen.get(key, 1) - 1)    # a retry is the same occurrence, not the next
                self.failures += 1
                if self.failures >= MAX_FAILURES_IN_A_ROW:
                    self.stopped = f"recording stopped after {self.failures} failed calls in a row"
                if status == 200:
                    status, answer = 502, {"error": "upstream answered 200 with something other than an answer"}
                return status, answer
            self.failures = 0
            try:
                cost = _cost(answer, hold)
            except Exception:                                      # usage we can't read: count the reservation
                cost = hold
            self.usd += cost
            self.dearest = max(self.dearest, cost)
            self.forwarded += 1
            got = answer.get("model")
            if model is not None and got != model and not (got is None and not is_typesafe(self.upstream)):
                self.stopped = (f"asked for {model}, the API answered as {got!r}: "
                                "recording stopped, the answer not kept")
                return 409, {"error": self.stopped}
        self.store.put(key, n, answer)
        return status, answer

    def _forward(self, body):
        """(status, answer, reached): reached is False only when the request cannot have reached the API."""
        u = urlsplit(self.upstream)
        cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        conn = cls(u.hostname, u.port, timeout=self.timeout)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        try:
            try:
                conn.connect()
            except OSError as e:                                # refused, no route, no DNS: nothing was sent
                return 502, {"error": f"upstream unreachable: {type(e).__name__}"}, False
            try:
                conn.request("POST", u.path or "/", body=body, headers=headers)
                resp = conn.getresponse()
                raw = resp.read()
            except (OSError, http.client.HTTPException) as e:
                return 502, {"error": f"upstream failed: {type(e).__name__}"}, True
        finally:
            conn.close()
        try:
            return resp.status, json.loads(raw), True
        except ValueError:
            return 502, {"error": f"upstream answered {resp.status} without JSON"}, True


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
            h = {"mode": recorder.mode, "recorded": len(recorder.store),
                 "forwarded": recorder.forwarded, "usd": round(recorder.spent, 6), "cap_usd": recorder.max_usd,
                 "record_models": sorted(recorder.record_models) if recorder.record_models else "all"}
            if recorder.refused or recorder.stopped:
                h.update(refused_at_cap=recorder.refused, stopped=recorder.stopped)
            if recorder.mode == "estimate":
                h.update(would_forward=recorder.would, would_usd=round(recorder.would_usd, 6),
                         no_stand_in=recorder.missing, stand_in=recorder.stand_in,
                         note=f"the calls and cost of {recorder.stand_in}'s path: the real model's answers can lead "
                              "to more or fewer calls; see steerdemo plan for the most it could make")
            self._send(200, h)

        def log_message(self, fmt, *args):           # quiet: requests carry no secrets, but logs aren't needed
            pass

    return ThreadingHTTPServer((host, port), Handler)


def serve(store_path, mode, port=8090, upstream=UPSTREAM, max_usd=0.25, record_models=None, stand_in=None):
    rec = Recorder(Store(store_path), mode, upstream,
                   os.environ.get("TYPESAFE_API_KEY") if mode == "record" else None, max_usd,
                   record_models=record_models, stand_in=stand_in)
    srv = make_server(rec, port=port)
    print(f"recorder: {mode} mode on :{port}, {len(rec.store):,} answers in {store_path}"
          + (f", recording capped at ${max_usd}" if mode == "record" else "")
          + (f", only {', '.join(sorted(rec.record_models))}" if rec.record_models and mode != "replay" else "")
          + (f", {stand_in} standing in" if mode == "estimate" else ""), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print(f"recorder: forwarded {rec.forwarded:,} requests, ${rec.spent:.4f}"
              + (f"; estimate: would forward {rec.would}, ${rec.would_usd:.4f}, {rec.missing} without a stand-in"
                 if mode == "estimate" else ""), flush=True)
