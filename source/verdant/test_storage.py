import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

temp = tempfile.TemporaryDirectory()
os.environ["VERDANT_DATA_DIR"] = temp.name
import storage


class StorageTests(unittest.TestCase):
    def setUp(self):
        with storage.connection() as db:
            db.executescript("DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS cases; DROP TABLE IF EXISTS memory; DROP TABLE IF EXISTS events;")
        storage.initialize()

    def test_customer_isolation(self):
        self.assertIn("error", storage.get_order("C002", "VD-1001"))
        storage.save_memory("C001", "resolution_preference", "refund")
        self.assertEqual(storage.memories("C002"), [])

    def test_delayed_cannot_refund(self):
        self.assertIn("error", storage.propose("C001", "VD-1001", "refund", "test", "REFUND-01"))

    def test_change_event_invalidates_old_plan(self):
        old = storage.propose("C001", "VD-1001", "investigation", "Delayed", "SHIP-01")
        storage.change_status("VD-1001", "lost")
        self.assertEqual(storage.rows("cases")[0]["status"], "stale")
        self.assertIn("no longer pending", storage.review(old["case_id"], "approved"))
        new = storage.propose("C001", "VD-1001", "refund", "Confirmed lost", "REFUND-01")
        self.assertIn("approved", storage.review(new["case_id"], "approved"))

    def test_out_of_stock(self):
        self.assertIn("error", storage.propose("C002", "VD-1003", "replacement", "Lost", "EXCHANGE-01"))

    def test_retries_are_idempotent(self):
        first = storage.propose("C001", "VD-1001", "investigation", "Delayed", "SHIP-01")
        again = storage.propose("C001", "VD-1001", "investigation", "Delayed", "SHIP-01")
        self.assertEqual(first["case_id"], again["case_id"])
        self.assertEqual(len(storage.rows("cases")), 1)

    def test_memory_survives_new_process(self):
        storage.save_memory("C001", "resolution_preference", "refund")
        code = "import storage; assert storage.memories('C001')[0]['value'] == 'refund'"
        result = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parent, env=os.environ.copy(), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_policy_and_action(self):
        self.assertIn("error", storage.propose("C001", "VD-1001", "pay", "x", "SHIP-01"))
        self.assertIn("error", storage.propose("C001", "VD-1001", "investigation", "x", "MADE-UP"))

    def test_seed_preserves_changes(self):
        storage.change_status("VD-1001", "lost")
        storage.initialize()
        self.assertEqual(storage.get_order("C001", "VD-1001")["status"], "lost")


if __name__ == "__main__":
    unittest.main(verbosity=2)
