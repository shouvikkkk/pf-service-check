import unittest
from datetime import date

from pfservice.audit import audit_jobs, threshold_status
from pfservice.records import Job


def job(name, joining, exit_, eps=False):
    return Job(employer=name, joining=joining, exit=exit_,
               eps_withdrawn=eps)


class TestAudit(unittest.TestCase):
    def test_single_job_inclusive_days(self):
        audit = audit_jobs(
            [job("A", date(2020, 1, 1), date(2020, 12, 31))],
            as_of=date(2026, 1, 1))
        self.assertEqual(audit.chain_days, 366)  # leap year, both ends

    def test_overlap_counted_once(self):
        audit = audit_jobs([
            job("A", date(2018, 6, 1), date(2021, 3, 31)),
            job("B", date(2021, 3, 15), date(2024, 11, 30)),
        ], as_of=date(2026, 1, 1))
        self.assertEqual(audit.overlaps, [("A", "B", 17)])
        self.assertEqual(audit.double_counted_days, 17)
        naive = (date(2021, 3, 31) - date(2018, 6, 1)).days + 1 + \
            (date(2024, 11, 30) - date(2021, 3, 15)).days + 1
        self.assertEqual(audit.chain_days, naive - 17)
        self.assertTrue(any(f.severity == "fix"
                            for f in audit.findings))

    def test_adjacent_jobs_no_gap_no_overlap(self):
        audit = audit_jobs([
            job("A", date(2020, 1, 1), date(2020, 12, 31)),
            job("B", date(2021, 1, 1), date(2021, 12, 31)),
        ], as_of=date(2026, 1, 1))
        self.assertEqual(audit.overlaps, [])
        self.assertEqual(audit.gaps, [])
        self.assertEqual(audit.chain_days, 366 + 365)

    def test_gap_reported(self):
        audit = audit_jobs([
            job("A", date(2020, 1, 1), date(2020, 12, 31)),
            job("B", date(2021, 6, 1), date(2021, 12, 31)),
        ], as_of=date(2026, 1, 1))
        self.assertEqual(audit.gaps, [("A", "B", 151)])

    def test_eps_withdrawal_breaks_chain(self):
        audit = audit_jobs([
            job("A", date(2015, 1, 1), date(2018, 12, 31), eps=True),
            job("B", date(2019, 6, 1), date(2024, 5, 31)),
        ], as_of=date(2026, 1, 1))
        self.assertEqual(audit.withdrawn_days, 1461)  # 2015-2018 incl leap
        self.assertEqual(
            audit.chain_days,
            (date(2024, 5, 31) - date(2019, 6, 1)).days + 1)

    def test_withdrawal_closes_all_earlier_jobs(self):
        audit = audit_jobs([
            job("A", date(2014, 1, 1), date(2016, 12, 31)),
            job("B", date(2017, 1, 1), date(2019, 12, 31), eps=True),
            job("C", date(2020, 1, 1), date(2020, 12, 31)),
        ], as_of=date(2026, 1, 1))
        self.assertEqual(audit.chain_days, 366)
        self.assertGreater(audit.withdrawn_days, 2000)

    def test_missing_exit_counted_to_as_of_and_flagged(self):
        audit = audit_jobs(
            [job("A", date(2025, 2, 1), None)],
            as_of=date(2025, 2, 28))
        self.assertEqual(audit.chain_days, 28)
        self.assertTrue(any("no exit date" in f.text
                            for f in audit.findings))

    def test_exit_before_joining_is_error_not_counted(self):
        audit = audit_jobs(
            [job("A", date(2021, 1, 1), date(2020, 1, 1))],
            as_of=date(2026, 1, 1))
        self.assertEqual(audit.chain_days, 0)
        self.assertEqual(len(audit.errors), 1)

    def test_duplicate_row_counted_once(self):
        row = job("A", date(2020, 1, 1), date(2020, 12, 31))
        audit = audit_jobs([row, job("A", date(2020, 1, 1),
                                     date(2020, 12, 31))],
                           as_of=date(2026, 1, 1))
        self.assertEqual(audit.chain_days, 366)

    def test_future_joining_not_counted(self):
        audit = audit_jobs(
            [job("A", date(2030, 1, 1), None)],
            as_of=date(2026, 1, 1))
        self.assertEqual(audit.chain_days, 0)


class TestThreshold(unittest.TestCase):
    def test_below(self):
        status, text = threshold_status(2000)
        self.assertEqual(status, "below")
        self.assertIn("short of the", text)

    def test_close_is_not_a_verdict(self):
        status, text = threshold_status(3653)
        self.assertEqual(status, "close")
        self.assertIn("too close", text)

    def test_above(self):
        status, _ = threshold_status(5000)
        self.assertEqual(status, "above")


if __name__ == "__main__":
    unittest.main()
