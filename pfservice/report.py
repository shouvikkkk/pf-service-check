"""Plain-language report rendering (text / markdown / JSON)."""

from __future__ import annotations

import json

from .audit import threshold_status, years_months

_SEVERITY_ORDER = {"fix": 0, "check": 1, "info": 2}
_SEVERITY_LABEL = {"fix": "FIX", "check": "CHECK", "info": "NOTE"}


def _duration(days):
    years, months = years_months(days)
    return f"about {years} year(s) {months} month(s) ({days} days)"


def render_text(audit):
    lines = []
    lines.append("PF / EPS service check")
    lines.append(f"As of: {audit.as_of}")
    lines.append("")
    lines.append("Your jobs, as given:")
    for job in audit.jobs:
        exit_text = job.exit.isoformat() if job.exit else "no exit date"
        eps = "  [EPS withdrawn]" if job.eps_withdrawn else ""
        lines.append(
            f"  {job.employer}: {job.joining} to {exit_text}{eps}")
    lines.append("")
    lines.append(
        f"Service in the current chain: {_duration(audit.chain_days)}")
    if audit.withdrawn_days:
        lines.append(
            "Service already settled/withdrawn (not counted above): "
            f"{_duration(audit.withdrawn_days)}")
    if audit.double_counted_days:
        lines.append(
            f"Overlapping days counted once, not twice: "
            f"{audit.double_counted_days}")
    _, status_text = threshold_status(audit.chain_days)
    lines.append("")
    lines.append(status_text)
    if audit.gaps:
        lines.append("")
        lines.append("Gaps between jobs (30 days or more):")
        for after, before, days in audit.gaps:
            lines.append(
                f"  {days} days between {after} and {before}. "
                "A gap does not erase earlier service by itself; "
                "it just adds nothing.")
    findings = sorted(audit.findings,
                      key=lambda f: _SEVERITY_ORDER[f.severity])
    if findings or audit.errors:
        lines.append("")
        lines.append("What to fix or check, most important first:")
        for error in audit.errors:
            lines.append(f"  [FIX] {error}")
        for finding in findings:
            label = _SEVERITY_LABEL[finding.severity]
            lines.append(f"  [{label}] {finding.text}")
    else:
        lines.append("")
        lines.append("No problems found in the dates given.")
    lines.append("")
    lines.append(
        "This is an audit of the dates you typed, not an EPFO "
        "decision. It cannot see contribution months, "
        "non-contributory periods, or whether service was actually "
        "transferred between member IDs. Compare with View > "
        "Service History on the EPFO member portal.")
    return "\n".join(lines) + "\n"


def render_markdown(audit):
    text = render_text(audit)
    return "# " + text.replace("\n", "\n", 1)


def render_json(audit):
    status, status_text = threshold_status(audit.chain_days)
    payload = {
        "as_of": audit.as_of.isoformat(),
        "jobs": [
            {
                "employer": job.employer,
                "joining": job.joining.isoformat(),
                "exit": job.exit.isoformat() if job.exit else None,
                "eps_withdrawn": job.eps_withdrawn,
            }
            for job in audit.jobs
        ],
        "chain_days": audit.chain_days,
        "withdrawn_days": audit.withdrawn_days,
        "double_counted_days": audit.double_counted_days,
        "overlaps": [
            {"a": a, "b": b, "days": days}
            for a, b, days in audit.overlaps
        ],
        "gaps": [
            {"after": after, "before": before, "days": days}
            for after, before, days in audit.gaps
        ],
        "ten_year_status": status,
        "ten_year_note": status_text,
        "findings": [
            {"severity": f.severity, "text": f.text}
            for f in audit.findings
        ],
        "errors": audit.errors,
    }
    return json.dumps(payload, indent=2) + "\n"
