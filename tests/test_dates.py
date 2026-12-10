import unittest
from datetime import date

from pfservice.dates import DateParseError, parse_date, parse_yes_no


class TestParseDate(unittest.TestCase):
    def test_indian_day_first(self):
        self.assertEqual(parse_date("05/06/2018"), (date(2018, 6, 5), False))

    def test_iso(self):
        self.assertEqual(parse_date("2018-06-01"), (date(2018, 6, 1), False))

    def test_written_month(self):
        self.assertEqual(parse_date("1 Jun 2018"), (date(2018, 6, 1), False))
        self.assertEqual(
            parse_date("01-June-2018"), (date(2018, 6, 1), False))

    def test_dashes_and_dots(self):
        self.assertEqual(parse_date("01-06-2018"), (date(2018, 6, 1), False))
        self.assertEqual(parse_date("01.06.2018"), (date(2018, 6, 1), False))

    def test_month_only_joining_assumes_first(self):
        self.assertEqual(parse_date("Jun 2018"), (date(2018, 6, 1), True))

    def test_month_only_exit_assumes_month_end(self):
        self.assertEqual(
            parse_date("Feb 2020", month_only_end=True),
            (date(2020, 2, 29), True))  # leap year

    def test_month_only_numeric(self):
        self.assertEqual(parse_date("06/2018"), (date(2018, 6, 1), True))

    def test_impossible_date_rejected(self):
        with self.assertRaises(DateParseError):
            parse_date("31/02/2020")

    def test_garbage_rejected(self):
        with self.assertRaises(DateParseError):
            parse_date("sometime in 2018")

    def test_blank_rejected(self):
        with self.assertRaises(DateParseError):
            parse_date("  ")


class TestYesNo(unittest.TestCase):
    def test_values(self):
        self.assertIs(parse_yes_no("yes"), True)
        self.assertIs(parse_yes_no("No"), False)
        self.assertIs(parse_yes_no(""), None)
        self.assertIs(parse_yes_no(None), None)


if __name__ == "__main__":
    unittest.main()
