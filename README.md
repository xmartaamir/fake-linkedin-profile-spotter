# Fake LinkedIn Profile Spotter

Paste a LinkedIn profile's **public signals** (typed in by hand) and get a
**trust score (0–100)** plus the red flags and clean signals behind it.

Built as a simple, standalone Python tool — standard library only, no
`pip install` needed. Part of a LinkedIn "container" series: one project,
one post, code you can open and run yourself.

## What it is

A quick second opinion before you trust a LinkedIn recruiter or contact.
You look at their public profile, answer 8 simple questions, and the tool
scores what you saw. Every flag prints **why** it fired, in plain words.

## What it is NOT

- **No scraping.** It never visits LinkedIn, never logs in, never reads
  private data. You type in only what anyone can already see.
- **No proof.** A score is a **warning, not proof**. A low score means
  "verify this person through a second channel" — not "this person is
  definitely fake". A high score is not a guarantee either.
- **No automation.** It cannot check a profile by itself — a human has to
  look at the profile and judge the signals (especially the name).

## How to run it

```bash
python3 spotter.py              # demo: the fictional 'Hiring Manager, UK' recruiter
python3 spotter.py --demo       # same as above
python3 spotter.py --interactive
                                # asks for each signal one by one
python3 spotter.py --json sample_profiles.json
                                # scores every profile in a JSON file
python3 spotter.py --json my_profile.json --html report.html
                                # also writes a readable HTML report
```

Python 3.8+ is enough. No extra packages.

### The JSON file format

One profile object, or a list of them. All fields are simple values
you read off the public profile:

```json
{
  "name": "Alex Carter",
  "headline": "Hiring Manager, UK — Crypto Recruiter",
  "account_age_months": 1,
  "has_real_photo": false,
  "posts_last_90_days": 0,
  "connections": 512,
  "job_offer_first_message": true,
  "has_headline": true,
  "has_about": true,
  "experience_entries": 2,
  "has_recommendations": true,
  "name_looks_generic": true
}
```

`sample_profiles.json` has 3 fictional examples you can run as-is.

## Scoring rules

Every profile starts at **100**. Each red flag subtracts points.
The score can never go below 0.

| # | Signal | Rule | Points |
|---|--------|------|--------|
| 1 | Account age | under 3 months old | −25 |
|   |            | 3–11 months old | −12 |
|   |            | 12–23 months old | −5 |
|   |            | 24+ months | 0 |
| 2 | Real profile photo | no real photo | −10 |
| 3 | Recent activity | 0 posts/comments in last 90 days | −12 |
|   |                 | 1–2 posts/comments in last 90 days | −6 |
|   |                 | 3+ posts/comments | 0 |
| 4 | Connections | under 50 | −8 |
|   |             | 50–199 | −4 |
|   |             | 200–499 | −2 |
|   |             | 500+ | 0 |
| 5 | Job offer in first message | yes | −20 |
| 6 | Profile completeness | 2+ of headline / About / experience missing | −12 |
|   |                      | 1 of them missing | −6 |
|   |                      | complete | 0 |
| 7 | Recommendations / endorsements | none at all | −5 |
| 8 | Generic / fake name | name looks generic, fake, or mismatched with the role (your judgement) | −10 |

The two heaviest flags are **account age under 3 months (−25)** and
**a job offer in the first message (−20)** — those two alone are the
classic fake-recruiter pattern.

### Verdict bands

| Score | Verdict | What it means |
|-------|---------|---------------|
| 70–100 | **LOW RISK** | Looks genuine — but stay alert, no score is a guarantee |
| 40–69 | **MEDIUM RISK** | Be careful — verify this person before trusting them |
| 0–39 | **HIGH RISK** | Likely fake / scam — do not share personal info or money |

## How the code maps to the scoring (function map)

| Function in `spotter.py` | What it does |
|---|---|
| `normalise(raw)` | Cleans one profile's signals; fills safe defaults for missing fields |
| `load_profiles_from_json(path)` | Reads one profile (object) or many (list) from a JSON file |
| `load_demo_profile()` | Loads the demo profile from `sample_profiles.json` (falls back to the built-in copy) |
| `check_account_age(p)` | Signal 1 — age bands: −25 / −12 / −5 / 0 |
| `check_photo(p)` | Signal 2 — no real photo: −10 |
| `check_activity(p)` | Signal 3 — posts in last 90 days: −12 / −6 / 0 |
| `check_connections(p)` | Signal 4 — connection bands: −8 / −4 / −2 / 0 |
| `check_job_offer(p)` | Signal 5 — job offer in first message: −20 |
| `check_completeness(p)` | Signal 6 — missing headline / About / experience: −12 / −6 / 0 |
| `check_recommendations(p)` | Signal 7 — no recommendations: −5 |
| `check_name(p)` | Signal 8 — generic / fake name: −10 |
| `score_profile(profile)` | Runs all 8 checks, adds up the deductions, picks the verdict band |
| `print_terminal_report(result)` | Prints the score, flags (with reasons), and clean signals |
| `generate_html_report(results, path)` | Writes the same numbers as a simple HTML report |
| `run_interactive()` | Asks for each signal one by one on the terminal |
| `main()` | Picks the mode (`--demo` / `--interactive` / `--json`) and runs it |

To change a weight, edit the number in the matching `check_*` function —
the score, the terminal report, and the HTML report all use the same
result, so they can never disagree.

## Example output

```
============================================================
  FAKE LINKEDIN PROFILE SPOTTER
============================================================
  Profile       : Alex Carter — Hiring Manager, UK — Crypto Recruiter
  Trust score   : 23/100
  Verdict       : HIGH RISK — likely fake / scam — do not share personal info or money
  Red flags     : 5
  Clean signals : 3

  RED FLAGS (why each one fired)
    [ -25] Account age: Account is only 1 month(s) old - real recruiters
           usually have accounts that are years old
    [ -20] Job offer in first message: Sent a job offer in the very first
           message - real recruiters introduce themselves first
    [ -12] Recent activity: No posts or comments in the last 90 days - a
           real professional usually leaves some trace
    [ -10] Profile photo: No real profile photo - fake profiles often use
           no photo, a stock photo, or a stolen one
    [ -10] Name: Name looks generic, fake, or mismatched with the claimed
           role - judge this yourself from the profile

  CLEAN SIGNALS
    [+] Healthy number of connections
    [+] Profile is complete (headline, About, experience)
    [+] Has recommendations / endorsements
```

## The three sample profiles (all fictional)

| Profile | Score | Verdict | Why |
|---------|-------|---------|-----|
| **Alex Carter** — "Hiring Manager, UK", crypto recruiter (the demo, matches the LinkedIn post image) | **23/100** | HIGH RISK | 1 month old, no photo, no activity, job offer in first message, generic name |
| **Sara Ahmed** — Data Analyst, Python & SQL | **96/100** | LOW RISK | 3-year-old account, real photo, active, complete — only a small deduction for 180 connections |
| **Alex Morgan** — Crypto Trader & Investment Advisor | **67/100** | MEDIUM RISK | 8 months old, 1 post in 90 days, 90 connections, no About section, no recommendations |

Run them all with `python3 spotter.py --json sample_profiles.json`.

## Verified by real runs (5 Dec 2026)

- `python3 -m py_compile spotter.py` — passes.
- `python3 spotter.py --demo` — **23/100 HIGH RISK, 5 red flags** (matches
  the LinkedIn container image exactly; the score comes from the rules,
  not hard-coded).
- `python3 spotter.py --json sample_profiles.json` — 23/100 HIGH RISK,
  96/100 LOW RISK, 67/100 MEDIUM RISK.
- `python3 spotter.py --interactive` (piped answers, all red flags) —
  4/100 HIGH RISK, 8 red flags.
- `python3 spotter.py --json sample_profiles.json --html spotter_report.html`
  — HTML scores and flag points match the terminal output exactly.

## License

Free to use and share. If you improve it, tell the author in the comments.
