"""Synthetic timeout and reconciliation tests. No network or external data."""
import sqlite3


class TransferStub:
    """Record every call, including duplicates. No provider-side deduplication."""
    def __init__(self, mode):
        self.mode = mode
        self.calls = []
        self.settled = []
        self.checks = []

    def send(self, ref, value):
        self.calls.append((ref, value))
        if self.mode == "decline":
            return "rejected"
        if self.mode != "unknown_before_debit":
            self.settled.append((ref, value))
        if self.mode != "success":
            raise TimeoutError("no reply")
        return "paid"

    def inquire(self, ref):
        self.checks.append(ref)
        if self.mode.startswith("unknown") or self.mode == "decline":
            return None
        return "paid" if any(row[0] == ref for row in self.settled) else None


class TransferFlow:
    def __init__(self, stub):
        self.stub = stub
        self.cx = sqlite3.connect(":memory:")
        self.cx.execute("CREATE TABLE demo(ref TEXT PRIMARY KEY, value INTEGER, state TEXT)")
        with self.cx:
            self.cx.execute("INSERT INTO demo VALUES ('demo', 123, 'ready')")

    def read(self):
        return self.cx.execute("SELECT ref, value, state FROM demo").fetchone()

    def set_state(self, new):
        with self.cx:
            self.cx.execute("UPDATE demo SET state=? WHERE ref='demo'", (new,))
        return new

    def send_if_allowed(self):
        ref, value, state = self.read()
        if state not in ("ready", "rejected"):
            return state
        self.set_state("checking")
        try:
            return self.set_state(self.stub.send(ref, value))
        except TimeoutError:
            return self.read()[2]

    def reconcile(self, limit=2):
        ref, _, state = self.read()
        if state != "checking":
            return state
        for _ in range(limit):
            if self.stub.inquire(ref) == "paid":
                return self.set_state("paid")
        return self.set_state("manual")
