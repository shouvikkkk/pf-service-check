"""Command line: check a service-history file, or print a template."""

from __future__ import annotations

import argparse
import sys
from datetime import date

from . import __version__
from .audit import audit_jobs
from .dates import DateParseError, parse_date
from .records import load_jobs
from .report import render_json, render_markdown, render_text

TEMPLATE = """employer,joining_date,exit_date,eps_withdrawn
Company A,01/06/2018,31/03/2021,no
Company B,15/04/2021,30/11/2024,no
Company C,01/12/2024,,no
"""

_RENDERERS = {"text": render_text, "md": render_markdown,
              "json": render_json}


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pf-service-check",
        description="Check whether the joining/exit dates across "
                    "your jobs add up to 10 years of PF pension "
                    "(EPS) service, and find the record mistakes "
                    "that break it.")
    parser.add_argument("--version", action="version",
                        version=f"pf-service-check {__version__}")
    sub = parser.add_subparsers(dest="command")

    check = sub.add_parser(
        "check", help="audit a CSV/JSON service-history file")
    check.add_argument("file", help="CSV or JSON file with employer, "
                                    "joining_date, exit_date, "
                                    "eps_withdrawn columns")
    check.add_argument("--as-of", default=None,
                       help="count a job with no exit date up to "
                            "this date (default: today)")
    check.add_argument("--format", choices=sorted(_RENDERERS),
                       default="text")
    check.add_argument("--out", default=None,
                       help="write the report to this file too")

    sub.add_parser("template",
                   help="print a blank service-history CSV to fill in")

    args = parser.parse_args(argv)
    if args.command == "template":
        sys.stdout.write(TEMPLATE)
        return 0
    if args.command != "check":
        parser.print_help()
        return 2

    as_of = date.today()
    if args.as_of:
        try:
            as_of, _ = parse_date(args.as_of)
        except DateParseError as exc:
            print(f"error: --as-of: {exc}", file=sys.stderr)
            return 2
    try:
        with open(args.file, encoding="utf-8-sig") as handle:
            text = handle.read()
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc.strerror}",
              file=sys.stderr)
        return 2
    try:
        jobs, problems = load_jobs(text, args.file)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not jobs:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        print("error: no usable job records found", file=sys.stderr)
        return 2

    audit = audit_jobs(jobs, as_of=as_of, input_problems=problems)
    report = _RENDERERS[args.format](audit)
    sys.stdout.write(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(report)
    if audit.errors:
        return 2
    if any(f.severity in ("fix", "check") for f in audit.findings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
