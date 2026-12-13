"""Offline tests for the hard-versus-application storage-control taxonomy."""

import unittest

from pilot.acquisition.enforcement import (
    CONTROLS,
    FILESYSTEM_QUOTA,
    FIXED_SIZE_VOLUME,
    PROCESS_ISOLATION,
    enforcement_ready,
    get_control,
    hard_disk_controls,
    provisioned,
    readiness_report,
)


class TaxonomyTests(unittest.TestCase):
    def test_application_controls_are_not_hard_disk_controls(self):
        guard = get_control("CellStorageGuard")
        ledger = get_control("AggregateLedger")
        monitor = get_control("ScratchMonitor")
        for control in (guard, ledger, monitor):
            self.assertFalse(control.hard_limit)
            self.assertFalse(control.bounds_disk_spill)
        self.assertNotIn(guard, hard_disk_controls())

    def test_hard_controls_exist_but_are_not_provisioned(self):
        hard = hard_disk_controls()
        self.assertEqual(
            {control.kind for control in hard},
            {FILESYSTEM_QUOTA, FIXED_SIZE_VOLUME},
        )
        self.assertTrue(all(control.provisioned is False for control in hard))
        self.assertFalse(enforcement_ready())

    def test_job_object_is_process_isolation_not_disk_enforcement(self):
        job = get_control("Windows Job Object memory/process limits")
        self.assertEqual(job.kind, PROCESS_ISOLATION)
        self.assertTrue(job.hard_limit)
        self.assertFalse(job.bounds_disk_spill)
        self.assertNotIn(job, hard_disk_controls())

    def test_marking_a_quota_provisioned_only_flips_the_disk_readiness(self):
        updated = provisioned("NTFS per-user disk quota")
        self.assertTrue(enforcement_ready(updated))
        report = readiness_report(updated)
        self.assertFalse(report["application_only"])
        self.assertEqual(
            report["provisioned_hard_disk_control_names"],
            ("NTFS per-user disk quota",),
        )
        self.assertFalse(report["job_object_provisioned"])

    def test_unknown_control_is_refused(self):
        with self.assertRaises(KeyError):
            get_control("not-a-control")
        with self.assertRaises(KeyError):
            provisioned("not-a-control")

    def test_readiness_report_lists_the_blockers(self):
        report = readiness_report()
        self.assertTrue(report["application_only"])
        self.assertEqual(report["provisioned_hard_disk_control_names"], ())
        self.assertGreaterEqual(len(report["blockers"]), 3)
        self.assertEqual(len(CONTROLS), 8)


if __name__ == "__main__":
    unittest.main()
