"""Read-only transport for delayed Q000 checks, scoped to one validator subprocess.

The default reader asks for a whole UTC day at once. A short-retention
provider may serve that list but prune blocks during the two local scans.
Preserve the complete finalized list first. Relay full getBlock responses
from the archival endpoint without rewriting any transaction or RPC error.
The daily wrapper separately requires full agreement on the produced slots.
"""
from bisect import bisect_left, bisect_right
from contextlib import contextmanager
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from public_rpc import DEFAULT
from q000_store import atomic, gzip, read, sha

MAINNET = "https://api.mainnet-beta.solana.com"
OPTIONS = {"encoding": "json", "transactionDetails": "full", "rewards": False,
           "maxSupportedTransactionVersion": 1, "commitment": "finalized"}


def subset(frame, lo, hi):
    """Answer only ranges wholly inside the preserved request."""
    if type(lo) is not int or type(hi) is not int or not frame["start"] <= lo <= hi <= frame["end"]:
        raise ValueError("outside preserved range")
    slots = frame["slots"]
    return slots[bisect_left(slots, lo):bisect_right(slots, hi)]


def check_frame(frame, info):
    slots = frame["slots"]
    if (frame["peer"] != urlsplit(DEFAULT).hostname or frame["day"] != info["day"] or
            frame["inventory"] != info["inventory_sha256"] or not slots or
            any(type(s) is not int for s in slots) or slots != sorted(set(slots)) or
            slots != subset(frame, frame["start"], frame["end"]) or
            not info["window"][1] <= frame["observed_utc"] <= time.time()):
        raise ValueError("invalid or unrelated preserved frame")


def saved_frame(folder, snapshot, info, source, scored):
    """Pin before the first draw. A retry cannot add a frame to an issued score."""
    marker = snapshot / "transport.json"
    path = folder / "audit" / "frames" / (info["day"] + ".json")
    if source is not None:
        if not marker.exists() and scored:
            raise ValueError("cannot add a transport to a scored day")
        frame = read(Path(source))
        check_frame(frame, info)
        if path.exists():
            if read(path) != frame:
                raise ValueError("conflicting preserved frame")
        else:
            atomic(path, frame)
        if not marker.exists():
            atomic(marker, {"frame_sha256": sha(path), "block_reader": urlsplit(MAINNET).hostname})
    if not marker.exists():
        if path.exists():
            raise ValueError("preserved frame missing its transport record")
        return None, {}
    record = read(marker)
    if (record["frame_sha256"] != sha(path) or record["block_reader"] != urlsplit(MAINNET).hostname):
        raise ValueError("preserved frame or transport changed")
    frame = read(path)
    check_frame(frame, info)
    return frame, record


class Relay:
    """A single upstream, no fallback, no change to the reader's retry policy."""
    def __init__(self, frame):
        self.frame = frame
        self.next_call = 0

    def fetch(self, body):
        delay = self.next_call - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self.next_call = time.monotonic() + 2.5
        req = Request(MAINNET, body, {"Content-Type": "application/json", "Accept-Encoding": "gzip"})
        try:
            with urlopen(req, timeout=80) as response:
                raw = response.read()
                if response.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                return 200, raw
        except HTTPError as exc:
            with exc:
                if exc.code == 429:
                    retry = exc.headers.get("Retry-After", "")
                    self.next_call = time.monotonic() + max(30, int(retry) if retry.isdigit() else 60)
                return exc.code, b""

    def request(self, body):
        q = json.loads(body)
        if not isinstance(q, dict) or q.get("jsonrpc") != "2.0" or q.get("id") != 1:
            raise ValueError("unexpected RPC envelope")
        params = q["params"]
        if q["method"] == "getBlocks" and len(params) == 3 and params[2] == {"commitment": "finalized"}:
            slots = subset(self.frame, params[0], params[1])
            return 200, json.dumps({"id": 1, "jsonrpc": "2.0", "result": slots}).encode()
        if (q["method"] == "getBlock" and len(params) == 2 and params[1] == OPTIONS and
                subset(self.frame, params[0], params[0])):
            return self.fetch(body)
        raise ValueError("unsupported read")


@contextmanager
def reader_url(reader, frame):
    if frame is None:
        yield reader
        return
    if reader != DEFAULT:
        raise ValueError("preserved frame must match the pinned reader")
    relay = Relay(frame)
    route = "/" + secrets.token_hex(24)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, *args):
            pass  # Never include the private loopback path in the journal.

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if self.path != route or not 0 < length <= 1024:
                    raise ValueError("invalid request")
                code, body = relay.request(self.rfile.read(length))
            except (KeyError, TypeError, ValueError):
                code, body = 400, b""
            except (OSError, EOFError, HTTPException):
                code, body = 502, b""
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{route}"
        finally:
            server.shutdown()
            thread.join()
