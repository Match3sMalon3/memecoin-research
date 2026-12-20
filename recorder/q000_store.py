"""Minute files and coverage evidence for Q000. The registered reader consumes ordinary gzip JSONL."""
import hashlib
import json
import os
import shutil
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    import orjson
    loads = orjson.loads
    def dumps(value):
        try:
            return orjson.dumps(value)
        except TypeError:  # signed i128 reserve outside the JSON encoder's 64-bit range
            return json.dumps(value, separators=(",", ":")).encode()
except ImportError:  # The original fixture tests need only websockets.
    loads = json.loads

    def dumps(value):
        return json.dumps(value, separators=(",", ":")).encode()

try:
    from isal import igzip as gzip
except ImportError:
    import gzip

RESERVE = 4 * 1024**3  # Leave the operating system 4 GiB, without pruning the recording.
DISK_EXIT = 73


class LowSpace(Exception):
    pass


def check_space(folder, reserve=RESERVE):
    free = shutil.disk_usage(folder).free
    if free < reserve:
        raise LowSpace(f"{free} bytes available, reserve {reserve}; data retained")


def utc(t):
    return time.strftime("%Y%m%d_%H%M", time.gmtime(t))


def sha(path):
    with open(path, "rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as f:
        f.write(dumps(value) + b"\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read(path):
    return loads(Path(path).read_bytes())


class Stream:
    """Only vouch for the interior of an uninterrupted ordered subscription.

    The first and last slots on a socket can be partial. After a jump the slots
    on BOTH sides are suspect. Duplicates from a second socket can still prove
    coverage independently. This is a recovery hint, never a completeness test.
    """
    def __init__(self):
        self.slot = None
        self.left = False

    def observe(self, slot):
        if self.slot == slot:
            return None
        old, left = self.slot, self.left
        self.slot = slot
        self.left = old is not None and slot == old + 1
        return old if left and self.left else None


class Writer:
    """Publish a minute's index last. Interrupted members never hide later gzip members."""
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        layout = self.folder / "layout.json"
        if not layout.exists():
            if any(self.folder.glob("rec3_*")):
                raise RuntimeError("refusing an existing legacy data directory; choose an empty path")
            atomic(layout, {"layout": "q000-minute-v1", "started": time.time()})
        if read(layout)["layout"] != "q000-minute-v1":
            raise RuntimeError("incompatible layout")
        self.index = self.folder / "index"
        self.index.mkdir(exist_ok=True)
        self.log = (self.folder / "recorder_log.txt").open("a", buffering=1)
        self.f = None
        self.minute = None
        self.last_space_check = 0
        check_space(self.folder)
        # SIGKILL / power failure: keep the bytes, force canonical recovery of the gap.
        for f in self.folder.glob("rec3_*.jsonl.gz.part"):
            self.quarantine(f)
            # Power loss immediately after moving a sealed file back to .part.
            stale = self.index / (f.name[5:18] + ".json")
            if stale.exists():
                self.quarantine(stale)
        for f in self.folder.glob("rec3_*.jsonl.gz"):
            if not (self.index / (f.name[5:18] + ".json")).exists():
                self.quarantine(f)

    def quarantine(self, f):
        dest = self.folder / "interrupted"
        dest.mkdir(exist_ok=True)
        os.replace(f, dest / f"{time.time_ns()}-{f.name}")
        self.note(f"unsealed {f.name} preserved in interrupted/; recover gap from chain")

    def note(self, msg):
        line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
        print(line, flush=True)
        self.log.write(line + "\n")

    def rotate(self, now):
        minute = int(now) // 60
        if now - self.last_space_check >= 15:
            check_space(self.folder)
            self.last_space_check = now
        if minute == self.minute:
            return
        if self.minute is not None and minute < self.minute:
            raise RuntimeError("UTC minute moved backwards")
        self.seal()
        self.minute = minute
        stamp = utc(now)
        self.path = self.folder / f"rec3_{stamp}.jsonl.gz"
        self.part = self.path.with_suffix(".gz.part")
        self.meta = self.index / f"{stamp}.json"
        self.info = dict(start=minute * 60, lo=None, hi=None, first_ms=None, last_ms=None,
                         c=[], a=[], trunc=[], counts={}, anomalies={})
        if self.path.exists():  # graceful restart in the same minute
            old = read(self.meta)
            if sha(self.path) != old["sha256"]:
                raise RuntimeError(f"corrupt closed member {self.path}")
            self.info = old
            os.replace(self.path, self.part)
            self.meta.unlink()
        self.counts = Counter(self.info["counts"])
        self.anomalies = Counter(self.info["anomalies"])
        self.slots = {k: set(self.info[k]) for k in ("c", "a", "trunc")}
        self.f = gzip.open(self.part, "ab", compresslevel=2)

    def observe(self, slot, stream, program, now):
        self.rotate(now)
        interior = stream.observe(slot)
        if interior is not None:
            self.slots[program].add(interior)
        v = self.info
        v["lo"] = slot if v["lo"] is None else min(v["lo"], slot)
        v["hi"] = slot if v["hi"] is None else max(v["hi"], slot)
        v["last_ms"] = int(now * 1000)
        if v["first_ms"] is None:
            v["first_ms"] = v["last_ms"]

    def write(self, row):
        k = row["k"]
        self.counts[k] += 1
        if k == "trunc":
            self.slots[k].add(row["s"])
        self.f.write(dumps(row) + b"\n")

    def seal(self):
        if self.f is None:
            return
        self.f.close()
        self.f = None
        with self.part.open("rb") as f:
            os.fsync(f.fileno())
        os.replace(self.part, self.path)
        self.info.update({k: sorted(slots) for k, slots in self.slots.items()})
        self.info.update(sha256=sha(self.path), bytes=self.path.stat().st_size,
                         counts=dict(self.counts), anomalies=dict(self.anomalies))
        atomic(self.meta, self.info)

    def close(self):
        self.seal()
        self.log.close()
