"""The audit: union of service intervals, overlaps, gaps, EPS breaks.

Counting rules (stated plainly, because EPFO's exact rounding of
eligible service is EPFO's call, not this tool's):

- A job covers every day from joining to exit, both days included.
- Overlapping jobs are counted once. Two employers on the same day
  is one day of service, never two.
- A job with no exit date is counted up to the as-of date and
  flagged: if you actually left that job, the total is too high
  until the real exit date is added.
- Marking eps_withdrawn=yes on a job means the pension (EPS) part
  for service up to that job was settled/withdrawn. That stretch is
  shown separately and does not count toward the current chain.
  Withdrawing only the EPF balance is NOT an EPS withdrawal.
- Ten years is shown as about 3,653 days (10 x 365 + leap days).
  Within six months of that line the report says "too close to
  call" instead of pretending to decide eligibility.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

TEN_YEARS_DAYS = 3653
NEAR_THRESHOLD_DAYS = 183
GAP_REPORT_DAYS = 30


@dataclass
class Finding:
    severity: str   # "fix" | "check" | "info"
    text: str


@dataclass
class Audit:
    as_of: date
    jobs: list
    chain_days: int = 0
    withdrawn_days: int = 0
    double_counted_days: int = 0
    overlaps: list = field(default_factory=list)   # (a, b, days)
    gaps: list = field(default_factory=list)       # (after, before, days)
    findings: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def _interval(job, as_of):
    return job.joining, (job.exit or as_of)


def _union_days(intervals):
    """Total days covered, overlaps counted once."""
    if not intervals:
        return 0
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1] + timedelta(days=1):
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return sum((end - start).days + 1 for start, end in merged)


def audit_jobs(jobs, as_of=None, input_problems=()):
    as_of = as_of or date.today()
    result = Audit(as_of=as_of, jobs=sorted(jobs, key=lambda j: j.joining))
    result.errors.extend(input_problems)

    usable = []
    seen = set()
    for job in result.jobs:
        key = (job.employer.lower(), job.joining, job.exit)
        if key in seen:
            result.findings.append(Finding(
                "check",
                f"{job.employer} ({job.joining} to "
                f"{job.exit or 'no exit date'}) appears twice - "
                "counted once. Delete the duplicate row."))
            continue
        seen.add(key)
        if job.exit and job.exit < job.joining:
            result.errors.append(
                f"{job.employer}: exit date {job.exit} is before "
                f"joining date {job.joining} - row not counted. "
                "One of the two dates is wrong in the record.")
            continue
        if job.joining > as_of:
            result.findings.append(Finding(
                "check",
                f"{job.employer}: joining date {job.joining} is in "
                "the future - not counted."))
            continue
        usable.append(job)
    result.jobs = usable

    # Split into withdrawn stretches and the current chain. A job
    # marked eps_withdrawn closes a stretch: it and everything
    # before it that has not already been closed is withdrawn.
    chain, withdrawn, pending = [], [], []
    for job in usable:
        pending.append(job)
        if job.eps_withdrawn:
            withdrawn.extend(pending)
            pending = []
            result.findings.append(Finding(
                "info",
                f"EPS marked withdrawn at {job.employer} "
                f"(exit {job.exit or 'no exit date'}): service up to "
                "that point is shown separately and does not count "
                "toward the current chain."))
    chain = pending

    result.chain_days = _union_days([_interval(j, as_of) for j in chain])
    result.withdrawn_days = _union_days(
        [_interval(j, as_of) for j in withdrawn])
    naive = sum(((j.exit or as_of) - j.joining).days + 1 for j in chain)
    result.double_counted_days = naive - result.chain_days

    for i, a in enumerate(usable):
        a_start, a_end = _interval(a, as_of)
        for b in usable[i + 1:]:
            b_start, b_end = _interval(b, as_of)
            start, end = max(a_start, b_start), min(a_end, b_end)
            if start <= end:
                days = (end - start).days + 1
                result.overlaps.append((a.employer, b.employer, days))
                result.findings.append(Finding(
                    "fix",
                    f"{a.employer} and {b.employer} overlap by "
                    f"{days} day(s). Overlapping service usually "
                    "means a wrong joining/exit date and can block "
                    "PF transfers - get the wrong date corrected. "
                    "Counted once here, not twice."))

    ordered = sorted(usable, key=lambda j: j.joining)
    for prev, nxt in zip(ordered, ordered[1:]):
        if prev.exit and nxt.joining > prev.exit + timedelta(days=1):
            gap = (nxt.joining - prev.exit).days - 1
            if gap >= GAP_REPORT_DAYS:
                result.gaps.append((prev.employer, nxt.employer, gap))

    for job in usable:
        if job.exit is None:
            result.findings.append(Finding(
                "fix",
                f"{job.employer} has no exit date. Counted up to "
                f"{as_of} as if still working there. If you left, "
                "add the exit date - a missing exit date can block "
                "online PF transfer and inflates this total."))
        if job.joining_approx or job.exit_approx:
            which = []
            if job.joining_approx:
                which.append("joining")
            if job.exit_approx:
                which.append("exit")
            result.findings.append(Finding(
                "check",
                f"{job.employer}: {' and '.join(which)} date was "
                "month-only, so an exact day was assumed. Replace "
                "it with the real date from the portal."))
    return result


def years_months(days):
    """(years, months) approximation for plain-language display."""
    years, rem = divmod(days, 365)
    months = rem * 12 // 365
    return years, months


def threshold_status(chain_days):
    """Plain words about the 10-year line. Never an eligibility verdict."""
    diff = chain_days - TEN_YEARS_DAYS
    if abs(diff) <= NEAR_THRESHOLD_DAYS:
        return ("close",
                "Your recorded service is within about six months of "
                "the 10-year line - too close for this tool to call. "
                "EPFO's own counting (contribution months, "
                "non-contributory periods, rounding) decides. "
                "Check the exact service history on the portal and "
                "fix every finding below before relying on it.")
    if diff > 0:
        years, months = years_months(diff)
        return ("above",
                f"Recorded service is about {years} year(s) "
                f"{months} month(s) beyond the 10-year line, on the "
                "dates given. That is the service-length condition "
                "for a monthly EPS pension; age and EPFO's own "
                "records still decide the actual claim.")
    years, months = years_months(-diff)
    return ("below",
            f"About {years} year(s) {months} month(s) short of the "
            "10-year line, on the dates given. Every further month "
            "of EPS-covered service that stays un-withdrawn counts "
            "toward it.")
