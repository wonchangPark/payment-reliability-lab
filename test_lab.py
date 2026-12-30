import unittest

from lab import TransferFlow, TransferStub


class RecoveryTest(unittest.TestCase):
    def init(self, mode):
        provider = TransferStub(mode)
        flow = TransferFlow(provider)
        self.addCleanup(flow.cx.close)
        return provider, flow

    def test_control_stub_has_no_silent_deduplication(self):
        provider, _ = self.init("lost_after_debit")
        for _ in range(2):
            with self.assertRaises(TimeoutError):
                provider.send("demo", 123)
        self.assertEqual((len(provider.calls), len(provider.checks), len(provider.settled)), (2, 0, 2))

    def test_lost_after_debit(self):
        provider, flow = self.init("lost_after_debit")
        self.assertEqual(flow.send_if_allowed(), "checking")
        self.assertEqual(flow.read()[:2], ("demo", 123))
        self.assertEqual(flow.send_if_allowed(), "checking")
        self.assertEqual(flow.reconcile(), "paid")
        self.assertEqual(flow.send_if_allowed(), "paid")
        self.assertEqual((len(provider.calls), len(provider.checks), len(provider.settled)), (1, 1, 1))

    def test_unknown_kept_for_manual_review(self):
        for mode, debits in [("unknown_before_debit", 0), ("unknown_after_debit", 1)]:
            with self.subTest(mode=mode):
                provider, flow = self.init(mode)
                self.assertEqual(flow.send_if_allowed(), "checking")
                self.assertEqual(flow.reconcile(), "manual")
                self.assertEqual(flow.send_if_allowed(), "manual")
                self.assertEqual((len(provider.calls), len(provider.checks), len(provider.settled)), (1, 2, debits))

    def test_rejected_then_retry(self):
        provider, flow = self.init("decline")
        self.assertEqual(flow.send_if_allowed(), "rejected")
        self.assertEqual(len(provider.settled), 0)
        provider.mode = "success"
        self.assertEqual(flow.send_if_allowed(), "paid")
        self.assertEqual((len(provider.calls), len(provider.checks), len(provider.settled)), (2, 0, 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
