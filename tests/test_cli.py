import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from pfservice.cli import main
from pfservice.records import load_jobs


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestLoadJobs(unittest.TestCase):
    def test_header_aliases(self):
        jobs, problems = load_jobs(
            "Company,DOJ,DOE\nAcme,01/06/2018,31/03/2021\n")
        self.assertEqual(problems, [])
        self.assertEqual(jobs[0].employer, "Acme")

    def test_semicolon_csv(self):
        jobs, _ = load_jobs(
            "employer;joining_date;exit_date\n"
            "Acme;01/06/2018;31/03/2021\n")
        self.assertEqual(len(jobs), 1)

    def test_json_input(self):
        jobs, _ = load_jobs(json.dumps([{
            "employer": "Acme", "joining_date": "2018-06-01",
            "exit_date": None, "eps_withdrawn": "no"}]))
        self.assertIsNone(jobs[0].exit)

    def test_present_means_no_exit(self):
        jobs, _ = load_jobs(
            "employer,joining_date,exit_date\nAcme,01/06/2018,Present\n")
        self.assertIsNone(jobs[0].exit)

    def test_bad_row_reported_not_guessed(self):
        jobs, problems = load_jobs(
            "employer,joining_date,exit_date\n"
            "Acme,31/02/2018,31/03/2021\n"
            "Beta,01/06/2018,31/03/2021\n")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(len(problems), 1)


class TestCli(unittest.TestCase):
    def _file(self, text):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write(text)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_template(self):
        code, out, _ = run(["template"])
        self.assertEqual(code, 0)
        self.assertIn("eps_withdrawn", out)

    def test_clean_history_exit_0(self):
        path = self._file(
            "employer,joining_date,exit_date,eps_withdrawn\n"
            "A,01/01/2010,31/12/2021,no\n")
        code, out, _ = run(["check", path, "--as-of", "2026-01-01"])
        self.assertEqual(code, 0)
        self.assertIn("beyond the 10-year line", out)

    def test_overlap_exit_1(self):
        path = self._file(
            "employer,joining_date,exit_date,eps_withdrawn\n"
            "A,01/06/2018,31/03/2021,no\n"
            "B,15/03/2021,30/11/2024,no\n")
        code, out, _ = run(["check", path, "--as-of", "2026-01-01"])
        self.assertEqual(code, 1)
        self.assertIn("overlap by 17 day(s)", out)

    def test_missing_file_exit_2(self):
        code, _, err = run(["check", "/nonexistent/nope.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_json_format(self):
        path = self._file(
            "employer,joining_date,exit_date,eps_withdrawn\n"
            "A,01/01/2020,31/12/2020,no\n")
        code, out, _ = run(["check", path, "--format", "json",
                            "--as-of", "2026-01-01"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["chain_days"], 366)


if __name__ == "__main__":
    unittest.main()
