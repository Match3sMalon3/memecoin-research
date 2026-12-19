"""Read-only, paced, compressed transport for Q000 recovery and diagnostics.

The registered validator and reference reader remain unmodified. This client
does not retry through alternative endpoints or rotate identities.
"""
import http.client
import json
import os
import time
from urllib.parse import urlsplit

from q000_store import gzip, loads

READ_METHODS = {"getSlot", "getBlockTime", "getBlock", "getBlocks", "getTransaction",
                "getSignaturesForAddress", "getMultipleAccounts"}
DEFAULT = "https://solana-rpc.publicnode.com"


class Unavailable(RuntimeError):
    """Leave an unconfirmed range pending. Never treat an RPC failure as zero rows."""


class Client:
    def __init__(self, endpoint=None, interval=0.50):
        url = urlsplit(endpoint or os.getenv("Q000_RECOVERY_RPC", DEFAULT))
        if url.scheme != "https" or not url.hostname:
            raise ValueError("an HTTPS RPC is required")
        self.peer = url.hostname
        self.conn = http.client.HTTPSConnection(self.peer, url.port, timeout=25)
        self.path = (url.path or "/") + ("?" + url.query if url.query else "")
        self.interval = interval
        self.next = 0
        self.calls = self.wire_bytes = 0

    def call(self, method, params):
        if method not in READ_METHODS:
            raise ValueError("unsupported read method")
        payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        for attempt in range(3):
            delay = self.next - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            start = time.monotonic()
            self.next = start + self.interval
            self.calls += 1
            try:
                self.conn.request("POST", self.path, payload, {"Content-Type": "application/json",
                                                             "Accept-Encoding": "gzip"})
                response = self.conn.getresponse()
                raw = response.read()
                self.wire_bytes += len(raw)
                self.next = max(self.next, start + len(raw) / 1_500_000)
                if response.status == 429:
                    retry = response.getheader("Retry-After", "30")
                    wait = max(30, int(retry)) if retry.isdigit() else 60
                    self.next = time.monotonic() + wait
                    raise Unavailable(f"{method} throttled; stop for at least {wait}s")
                if response.status != 200:
                    raise Unavailable(f"{method} HTTP {response.status}")
                if response.getheader("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                reply = loads(raw)
                if reply.get("id") != 1 or reply.get("result") is None or "error" in reply:
                    code = (reply.get("error") or {}).get("code")
                    raise Unavailable(f"{method} missing result (RPC {code})")
                return reply["result"]
            except (OSError, EOFError, http.client.HTTPException, ValueError) as e:
                self.conn.close()
                if attempt == 2:
                    raise Unavailable(f"{method} {type(e).__name__}") from e
                self.next = time.monotonic() + 2 ** (attempt + 1)

    def produced(self, lo, hi):
        slots = self.call("getBlocks", [lo, hi, {"commitment": "finalized"}])
        if not isinstance(slots, list) or not slots or slots != sorted(set(slots)):
            raise Unavailable("invalid produced-slot list")
        if slots[0] < lo or slots[-1] > hi:
            raise Unavailable("out-of-range produced slot")
        return slots

    def block(self, slot):
        return self.call("getBlock", [slot, {"encoding": "json", "transactionDetails": "full",
                                             "rewards": False, "maxSupportedTransactionVersion": 1,
                                             "commitment": "finalized"}])
