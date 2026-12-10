"""Reading a service-history file (CSV or JSON) into job records."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import date

from .dates import DateParseError, parse_date, parse_yes_no

_EMPLOYER_KEYS = ("employer", "company", "establishment", "organisation",
                  "organization", "name")
_JOIN_KEYS = ("joining_date", "date_of_joining", "doj", "joined",
              "start_date", "from")
_EXIT_KEYS = ("exit_date", "date_of_exit", "doe", "left", "end_date",
              "to")
_EPS_KEYS = ("eps_withdrawn", "eps_settled", "pension_withdrawn",
             "withdrawn")


@dataclass
class Job:
    employer: str
    joining: date
    exit: date | None          # None = no exit date recorded
    eps_withdrawn: bool        # EPS (pension) settled for this stretch
    joining_approx: bool = False
    exit_approx: bool = False
    row: int = 0               # 1-based row in the input file


def _pick(row, keys):
    lowered = {str(k).strip().lower().replace(" ", "_"): v
               for k, v in row.items() if k is not None}
    for key in keys:
        if key in lowered and str(lowered[key] or "").strip() != "":
            return lowered[key]
    return None


def _rows_from_text(text, filename=""):
    stripped = text.strip()
    if not stripped:
        raise ValueError("the file is empty")
    if stripped.startswith("[") or filename.lower().endswith(".json"):
        data = json.loads(stripped)
        if isinstance(data, dict):
            data = data.get("jobs") or data.get("service_history") or []
        if not isinstance(data, list):
            raise ValueError("JSON input must be a list of job records")
        return data
    # Tolerate the semicolon/tab separators spreadsheet exports produce.
    sample = stripped.splitlines()[0]
    delimiter = max([",", ";", "\t"], key=sample.count)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("could not find a header row in the CSV file")
    return list(reader)


def load_jobs(text, filename=""):
    """Return (jobs, problems). Bad rows are reported, never guessed."""
    jobs, problems = [], []
    for index, row in enumerate(_rows_from_text(text, filename), start=1):
        if not isinstance(row, dict):
            problems.append(f"row {index}: not a record, skipped")
            continue
        if all(str(v or "").strip() == "" for v in row.values()):
            continue  # blank line
        employer = str(_pick(row, _EMPLOYER_KEYS) or "").strip()
        if not employer:
            employer = f"Job {index}"
        join_raw = _pick(row, _JOIN_KEYS)
        if join_raw is None:
            problems.append(
                f"row {index} ({employer}): no joining date, skipped")
            continue
        try:
            joining, joining_approx = parse_date(join_raw)
        except DateParseError as exc:
            problems.append(f"row {index} ({employer}): {exc}, skipped")
            continue
        exit_raw = _pick(row, _EXIT_KEYS)
        exit_date, exit_approx = None, False
        if exit_raw is not None and str(exit_raw).strip().lower() not in (
                "present", "current", "still working", "working", "-"):
            try:
                exit_date, exit_approx = parse_date(
                    exit_raw, month_only_end=True)
            except DateParseError as exc:
                problems.append(
                    f"row {index} ({employer}): {exc}, skipped")
                continue
        eps = parse_yes_no(_pick(row, _EPS_KEYS))
        jobs.append(Job(
            employer=employer, joining=joining, exit=exit_date,
            eps_withdrawn=bool(eps), joining_approx=joining_approx,
            exit_approx=exit_approx, row=index))
    return jobs, problems
