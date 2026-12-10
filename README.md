# pf-service-check

**Check whether the joining and exit dates across your jobs actually
add up to 10 years of PF pension (EPS) service — and find the record
mistakes that quietly break it.**

## The problem

Your monthly pension from EPS (the pension part of PF) needs at
least **10 years of eligible service**. That service can come from
many employers — 6 years in one company plus 4 in another counts —
but only if the records are right and the pension part was never
settled/withdrawn in between.

In real life the records are often wrong:

- A previous employer never marked your **exit date**, so the old
  job still looks "current" and PF transfer gets stuck.
- Two jobs **overlap** by a few weeks because one date was typed
  wrong.
- You **withdrew the pension (EPS) part** after an early job
  without realising that stretch of service then stops counting.
- Nobody can tell, just by looking at the portal's list of dates,
  whether it all adds up to 10 years or falls 7 months short.

As Moneycontrol put it: *"Even small mismatches in joining or exit
dates can disrupt service history."* The EPFO portal shows the raw
dates; pension calculators assume clean inputs. This tool audits
your actual messy history, offline, on your own computer — your
employment details never leave the machine. No account, no upload,
no API key.

## What it does

You give it one row per job (copied from **View → Service History**
on the EPFO member portal). It tells you, in plain words:

- Total service in your current chain, overlaps counted **once**,
  never twice.
- How far you are from the 10-year line — or honestly says
  *"too close to call"* when you are within about six months of it,
  because EPFO's own counting decides then.
- Every **overlap**, **missing exit date**, duplicate row, and
  impossible date, most important first, with what to get corrected.
- Gaps between jobs (a gap adds nothing, but by itself it does not
  erase earlier service).
- Service you already **settled/withdrawn** shown separately, so it
  is never silently mixed into the current total.

## Try it

You need Python 3.10 or newer. Nothing to install.

```bash
python -m pfservice template > my-service.csv   # blank file to fill
# edit my-service.csv with your jobs, then:
python -m pfservice check my-service.csv
```

Your file looks like this (dates can also be `2018-06-01`,
`1 Jun 2018`, or even month-only like `Jun 2018`):

```csv
employer,joining_date,exit_date,eps_withdrawn
Company A,01/06/2018,31/03/2021,no
Company B,15/03/2021,30/11/2024,no
Company C,01/02/2025,,no
```

Leave `exit_date` blank for your current job. Set `eps_withdrawn`
to `yes` only if the **pension (EPS) part** for that stretch was
settled — withdrawing just the PF balance is *not* an EPS
withdrawal, and the EPS record usually survives it.

Running the sample in this repo:

```bash
python -m pfservice check examples/my-service.csv --as-of 2026-12-10
```

```
PF / EPS service check
As of: 2026-12-10

Your jobs, as given:
  Company A: 2018-06-01 to 2021-03-31
  Company B: 2021-03-15 to 2024-11-30
  Company C: 2025-02-01 to no exit date

Service in the current chain: about 8 year(s) 4 month(s) (3053 days)
Overlapping days counted once, not twice: 17

About 1 year(s) 7 month(s) short of the 10-year line, on the dates given. Every further month of EPS-covered service that stays un-withdrawn counts toward it.

Gaps between jobs (30 days or more):
  62 days between Company B and Company C. A gap does not erase earlier service by itself; it just adds nothing.

What to fix or check, most important first:
  [FIX] Company A and Company B overlap by 17 day(s). Overlapping service usually means a wrong joining/exit date and can block PF transfers - get the wrong date corrected. Counted once here, not twice.
  [FIX] Company C has no exit date. Counted up to 2026-12-10 as if still working there. If you left, add the exit date - a missing exit date can block online PF transfer and inflates this total.

This is an audit of the dates you typed, not an EPFO decision. It cannot see contribution months, non-contributory periods, or whether service was actually transferred between member IDs. Compare with View > Service History on the EPFO member portal.
```

Other options: `--format md` or `--format json`, `--out report.txt`
to save the report, `--as-of YYYY-MM-DD` to count a current job up
to a chosen date. Exit code 0 = no problems found, 1 = things to
fix/check, 2 = the file could not be read.

## How it counts (no hidden maths)

- A job covers every day from joining to exit, both days included.
- Overlapping jobs are merged — the same day is never counted twice.
- A job with no exit date is counted up to today (or `--as-of`) and
  flagged, because if you actually left, that inflates the total.
- `eps_withdrawn=yes` closes that stretch: it and all earlier
  un-closed service is shown separately and excluded from the
  current chain.
- "10 years" is shown as about 3,653 days. Within six months of
  that line the tool refuses to give a verdict.

## Honest limitations

- This audits **the dates you type**. It cannot see whether EPS
  contributions were actually paid each month, non-contributory
  periods, wage ceilings, or whether service was transferred
  between member IDs under your UAN.
- It is **not** an EPFO decision and does not calculate pension
  amount. EPS rules also change over time (a new EPS took effect in
  2026) — always confirm on the EPFO portal / with EPFO before
  acting, especially before withdrawing anything.
- If you are unsure whether EPS was withdrawn for an old job, check
  the service history / claim status on the portal first; guessing
  `yes` or `no` changes the answer.

## Tests

```bash
python -m unittest discover -s tests
```

34 tests: messy date formats, overlap/gap maths, EPS-withdrawal
chain breaks, duplicate and impossible rows, CLI exit codes.

## Licence

MIT — see [LICENSE](LICENSE).
