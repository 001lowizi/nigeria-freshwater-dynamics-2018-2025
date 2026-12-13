"""Local storage, lock, retry and integrity control tests. No provider access."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from pilot.acquisition.resources import (
    AggregateLedger,
    AggregateLimitExceeded,
    CellStorageGuard,
    ConcurrentJobError,
    InsufficientDiskSpace,
    IntegrityError,
    RetryLimitExceeded,
    RetryPolicy,
    ScratchMonitor,
    SingleJobLock,
    StorageLimitExceeded,
    check_disk_space,
    cleanup_partial,
    verify_file,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class CellStorageTests(unittest.TestCase):
    def test_per_cell_limit_is_enforced_exactly(self):
        with tempfile.TemporaryDirectory() as tmp:
            guard = CellStorageGuard(Path(tmp), limit_bytes=100)
            guard.account(60)
            guard.account(40)
            self.assertEqual(guard.used_bytes, 100)
            self.assertEqual(guard.available_bytes, 0)
            with self.assertRaises(StorageLimitExceeded):
                guard.account(1)

    def test_recompute_reads_existing_cell_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "part.bin").write_bytes(b"x" * 30)
            guard = CellStorageGuard(Path(tmp), limit_bytes=100)
            self.assertEqual(guard.used_bytes, 30)
            self.assertEqual(guard.recompute(), 30)


class AggregateTests(unittest.TestCase):
    def test_reservation_persists_committed_bytes_and_refuses_overrun(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "aggregate.json"
            ledger = AggregateLedger(path, limit_bytes=100)
            ledger.reserve(60)
            ledger.consume(25)
            self.assertEqual(ledger.used_bytes, 25)
            self.assertEqual(ledger.reserved_bytes, 35)

            reopened = AggregateLedger(path, limit_bytes=100)
            self.assertEqual(reopened.used_bytes, 25)
            with self.assertRaises(AggregateLimitExceeded):
                reopened.reserve(76)

    def test_release_returns_unused_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = AggregateLedger(Path(tmp) / "aggregate.json", limit_bytes=100)
            ledger.reserve(40)
            ledger.release(40)
            self.assertEqual(ledger.reserved_bytes, 0)
            ledger.reserve(100)  # full capacity is available again

    def test_unreserved_accounting_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = AggregateLedger(Path(tmp) / "aggregate.json", limit_bytes=10)
            ledger.account(4)
            with self.assertRaises(AggregateLimitExceeded):
                ledger.account(7)


class DiskSpaceTests(unittest.TestCase):
    def test_insufficient_space_fails_before_writing(self):
        def tiny_disk(_path):
            return SimpleNamespace(free=50)

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(InsufficientDiskSpace):
                check_disk_space(tmp, 60, disk_usage=tiny_disk)
            check_disk_space(tmp, 40, disk_usage=tiny_disk)

    def test_negative_requirement_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                check_disk_space(tmp, -1)


class ScratchTests(unittest.TestCase):
    def test_scratch_usage_is_measured_and_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "scratch.bin").write_bytes(b"x" * 10)
            monitor = ScratchMonitor(Path(tmp), limit_bytes=10)
            monitor.assert_within_limit()
            strict = ScratchMonitor(Path(tmp), limit_bytes=5)
            with self.assertRaises(StorageLimitExceeded):
                strict.assert_within_limit()


class SingleJobLockTests(unittest.TestCase):
    def test_second_lock_fails_until_released(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.lock"
            first = SingleJobLock(path).acquire()
            try:
                with self.assertRaises(ConcurrentJobError):
                    SingleJobLock(path).acquire()
            finally:
                first.release()
            with SingleJobLock(path):
                self.assertTrue(path.exists())
            self.assertFalse(path.exists())

    def test_another_process_cannot_bypass_the_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.lock"
            holder = SingleJobLock(path).acquire()
            try:
                code = (
                    "import sys\n"
                    "from pilot.acquisition.resources import "
                    "SingleJobLock, ConcurrentJobError\n"
                    "try:\n"
                    f"    SingleJobLock({str(path)!r}).acquire()\n"
                    "except ConcurrentJobError:\n"
                    "    sys.exit(3)\n"
                    "sys.exit(0)\n"
                )
                env = dict(os.environ, PYTHONPATH=str(REPO_ROOT))
                result = subprocess.run(
                    [sys.executable, "-c", code],
                    cwd=REPO_ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 3, result.stderr)
            finally:
                holder.release()


class RetryTests(unittest.TestCase):
    def test_transient_failure_is_retried_up_to_the_limit(self):
        attempts = {"count": 0}

        def flaky():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise ValueError("temporary")
            return "ok"

        self.assertEqual(
            RetryPolicy(max_attempts=3).run(flaky, retry_on=(ValueError,)), "ok"
        )

    def test_exhausted_retries_raise(self):
        attempts = {"count": 0}

        def always_fails():
            attempts["count"] += 1
            raise ValueError("temporary")

        with self.assertRaises(RetryLimitExceeded):
            RetryPolicy(max_attempts=2).run(always_fails, retry_on=(ValueError,))
        self.assertEqual(attempts["count"], 2)

    def test_invalid_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            RetryPolicy(max_attempts=0)


class IntegrityTests(unittest.TestCase):
    def test_checksum_match_and_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "asset.bin"
            path.write_bytes(b"payload")
            digest = sha256(b"payload").hexdigest()
            self.assertEqual(verify_file(path, f"sha256:{digest}"), digest)
            with self.assertRaises(IntegrityError):
                verify_file(path, "sha256:" + "0" * 64)

    def test_partial_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "asset.part"
            path.write_bytes(b"partial")
            self.assertTrue(cleanup_partial(path))
            self.assertFalse(cleanup_partial(path))


if __name__ == "__main__":
    unittest.main()
