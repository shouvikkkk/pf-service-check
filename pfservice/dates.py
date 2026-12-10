"""Messy date parsing for dates copied off the EPFO service-history screen.

People copy these dates by hand, so the same history arrives as
01/06/2018, 2018-06-01, 1 Jun 2018, 01-06-2018, or sometimes just
Jun 2018 when the exact day is not remembered. All of those are
accepted. Impossible dates (31/02/2020) are rejected loudly, never
silently corrected.

Indian convention is day-first: 05/06/2018 is 5 June, not 6 May.
"""

from __future__ import annotations

import calendar
import re
from datetime import date

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11,
    "dec": 12,
}

_EXACT_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d",
    "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
    "%d/%m/%y", "%d-%m-%y",
    "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%B-%Y",
    "%b %d %Y", "%B %d %Y", "%b %d, %Y", "%B %d, %Y",
)

_MONTH_ONLY = re.compile(
    r"^(?P<mon>[A-Za-z]{3,9})[ .,-]+(?P<year>\d{4})$"
)
_MONTH_ONLY_NUM = re.compile(r"^(?P<mon>\d{1,2})[/-](?P<year>\d{4})$")


class DateParseError(ValueError):
    pass


def parse_date(text, *, month_only_end=False):
    """Parse one date. Returns (date, approximate_flag).

    Month-only input ("Jun 2018", "06/2018") is approximate: for a
    joining date we assume the 1st of the month, for an exit date the
    last day of the month (month_only_end=True). The caller must
    surface the approximation in its report.
    """
    if text is None:
        raise DateParseError("missing date")
    cleaned = " ".join(str(text).strip().split())
    if not cleaned:
        raise DateParseError("missing date")

    for fmt in _EXACT_FORMATS:
        try:
            from datetime import datetime

            return datetime.strptime(cleaned, fmt).date(), False
        except ValueError:
            continue

    match = _MONTH_ONLY.match(cleaned)
    if match:
        month = _MONTHS.get(match.group("mon").lower()[:4].rstrip("."))
        if month is None:
            month = _MONTHS.get(match.group("mon").lower()[:3])
        if month is not None:
            return _month_date(int(match.group("year")), month,
                               month_only_end), True

    match = _MONTH_ONLY_NUM.match(cleaned)
    if match:
        month = int(match.group("mon"))
        if 1 <= month <= 12:
            return _month_date(int(match.group("year")), month,
                               month_only_end), True

    raise DateParseError(f"could not read date {text!r}")


def _month_date(year, month, month_only_end):
    if month_only_end:
        return date(year, month, calendar.monthrange(year, month)[1])
    return date(year, month, 1)


def parse_yes_no(text):
    """True/False for yes/no-ish cell values, None when blank/unknown."""
    if text is None:
        return None
    value = str(text).strip().lower()
    if value in ("yes", "y", "true", "1", "withdrawn", "settled"):
        return True
    if value in ("no", "n", "false", "0", "not withdrawn", "-"):
        return False
    if value == "":
        return None
    return None
