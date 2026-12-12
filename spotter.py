#!/usr/bin/env python3
"""
Fake LinkedIn Profile Spotter
==============================
Paste a LinkedIn profile's PUBLIC signals (typed in by hand) and get a
trust score (0-100) plus the red flags and clean signals behind it.

  1. Account age            - very new accounts are the biggest warning sign
  2. Real profile photo     - no photo (or a stock photo) is a red flag
  3. Recent activity        - no posts/comments in the last 90 days
  4. Connections count      - very few connections for the claimed role
  5. Job offer, first msg   - a job offer in the very first message
  6. Profile completeness   - headline, About section, experience entries
  7. Recommendations        - none at all is a small warning sign
  8. Generic/fake name      - a name that looks made up or mismatched

Scoring: every profile starts at 100. Each red flag subtracts points
(the serious ones subtract more). 70-100 = LOW RISK, 40-69 = MEDIUM RISK,
0-39 = HIGH RISK. The score is a WARNING, not proof - always verify
a person through a second channel before trusting them.

Modes:
  python3 spotter.py                      run the built-in demo example
  python3 spotter.py --demo               same as above
  python3 spotter.py --interactive        answer one question at a time
  python3 spotter.py --json profiles.json score profiles from a JSON file
  python3 spotter.py --html report.html   also write an HTML report

This tool does NOT scrape LinkedIn, does NOT log in, and does NOT read
private data. You type in only what anyone can already see on a public
profile. Standard library only - no pip install needed.
"""

import argparse
import html as html_lib
import json
import sys
from datetime import date
from pathlib import Path
from string import Template

VERSION = "1.0.0"

SCRIPT_DIR = Path(__file__).resolve().parent
SAMPLE_JSON = SCRIPT_DIR / "sample_profiles.json"

# ----------------------------------------------------------------------
# Scoring rules (one clear rule per signal).
# Deductions are subtracted from a starting score of 100.
# ----------------------------------------------------------------------
# signal            rule                                    deduction
# ----------------------------------------------------------------------
# account age       < 3 months old                          -25
#                   3-11 months old                         -12
#                   12-23 months old                         -5
#                   24+ months                               0
# real photo        no real profile photo                    -10
# activity          0 posts/comments in last 90 days        -12
#                   1-2 posts/comments in last 90 days      -6
#                   3+ posts/comments                        0
# connections       under 50                                -8
#                   50-199                                  -4
#                   200-499                                 -2
#                   500+                                     0
# job offer         job offer in the first message          -20
# completeness      2+ of (headline, About, experience)      -12
#                   missing                                  -6
#                   1 of them missing
#                   complete                                 0
# recommendations   none at all                              -5
# generic name      name looks generic / fake / mismatched   -10
# ----------------------------------------------------------------------
# Verdict bands: 70-100 LOW RISK | 40-69 MEDIUM RISK | 0-39 HIGH RISK

# The built-in demo profile: a fictional 'Hiring Manager, UK' recruiter.
# It scores exactly 23/100 (HIGH RISK) with 5 red flags from the rules
# above: -25 (1 month old) -10 (no photo) -12 (no activity)
# -20 (job offer in first message) -10 (generic name) = -77.
DEMO_PROFILE = {
    "name": "Alex Carter",
    "headline": "Hiring Manager, UK — Crypto Recruiter",
    "account_age_months": 1,
    "has_real_photo": False,
    "posts_last_90_days": 0,
    "connections": 512,
    "job_offer_first_message": True,
    "has_headline": True,
    "has_about": True,
    "experience_entries": 2,
    "has_recommendations": True,
    "name_looks_generic": True,
    "note": "Fictional example — matches the LinkedIn container image.",
}

VERDICTS = (
    (70, "LOW RISK", "looks genuine — but stay alert, no score is a guarantee"),
    (40, "MEDIUM RISK", "be careful — verify this person before trusting them"),
    (0, "HIGH RISK", "likely fake / scam — do not share personal info or money"),
)


# ----------------------------------------------------------------------
# Loading profiles
# ----------------------------------------------------------------------

def normalise(raw):
    """Fill in missing fields with safe defaults and coerce types."""
    def as_bool(value, default):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in ("yes", "true", "1", "y")
        return default

    def as_int(value, default):
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return default

    return {
        "name": str(raw.get("name") or "Unnamed profile").strip(),
        "headline": str(raw.get("headline") or "").strip(),
        "account_age_months": as_int(raw.get("account_age_months"), 24),
        "has_real_photo": as_bool(raw.get("has_real_photo"), True),
        "posts_last_90_days": as_int(raw.get("posts_last_90_days"), 3),
        "connections": as_int(raw.get("connections"), 500),
        "job_offer_first_message": as_bool(raw.get("job_offer_first_message"), False),
        "has_headline": as_bool(raw.get("has_headline"), True),
        "has_about": as_bool(raw.get("has_about"), True),
        "experience_entries": as_int(raw.get("experience_entries"), 1),
        "has_recommendations": as_bool(raw.get("has_recommendations"), True),
        "name_looks_generic": as_bool(raw.get("name_looks_generic"), False),
        "note": str(raw.get("note") or "").strip(),
    }


def load_profiles_from_json(path):
    """Read one profile (a JSON object) or several (a JSON list)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return [normalise(data)]
    if isinstance(data, list):
        return [normalise(item) for item in data]
    print("[!] JSON file must contain one profile object or a list of them.")
    sys.exit(1)


def load_demo_profile():
    """The demo profile: first entry of sample_profiles.json, else built-in."""
    try:
        profiles = load_profiles_from_json(str(SAMPLE_JSON))
        if profiles:
            return profiles[0]
    except (OSError, ValueError):
        pass
    return normalise(DEMO_PROFILE)


# ----------------------------------------------------------------------
# The eight checks (one function per signal)
# ----------------------------------------------------------------------

def make_flag(signal, points, detail):
    return {"signal": signal, "points": points, "detail": detail}


def check_account_age(p):
    age = p["account_age_months"]
    if age < 3:
        return make_flag("Account age", -25,
                         f"Account is only {age} month(s) old - real recruiters "
                         "usually have accounts that are years old")
    if age < 12:
        return make_flag("Account age", -12,
                         f"Account is only {age} months old - still very new")
    if age < 24:
        return make_flag("Account age", -5,
                         f"Account is {age} months old - less than 2 years")
    return None


def check_photo(p):
    if not p["has_real_photo"]:
        return make_flag("Profile photo", -10,
                         "No real profile photo - fake profiles often use "
                         "no photo, a stock photo, or a stolen one")
    return None


def check_activity(p):
    posts = p["posts_last_90_days"]
    if posts == 0:
        return make_flag("Recent activity", -12,
                         "No posts or comments in the last 90 days - "
                         "a real professional usually leaves some trace")
    if posts <= 2:
        return make_flag("Recent activity", -6,
                         f"Only {posts} post(s)/comment(s) in the last 90 days - "
                         "very quiet for a real profile")
    return None


def check_connections(p):
    conn = p["connections"]
    if conn < 50:
        return make_flag("Connections", -8,
                         f"Only {conn} connections - very few for someone "
                         "claiming to be a recruiter or professional")
    if conn < 200:
        return make_flag("Connections", -4,
                         f"Only {conn} connections - a little low for an "
                         "established profile")
    if conn < 500:
        return make_flag("Connections", -2,
                         f"{conn} connections - under 500, a small warning sign")
    return None


def check_job_offer(p):
    if p["job_offer_first_message"]:
        return make_flag("Job offer in first message", -20,
                         "Sent a job offer in the very first message - "
                         "real recruiters introduce themselves first")
    return None


def check_completeness(p):
    missing = []
    if not p["has_headline"]:
        missing.append("headline")
    if not p["has_about"]:
        missing.append("About section")
    if p["experience_entries"] == 0:
        missing.append("experience entries")
    if len(missing) >= 2:
        return make_flag("Profile completeness", -12,
                         f"Profile is mostly empty - missing: {', '.join(missing)}")
    if len(missing) == 1:
        return make_flag("Profile completeness", -6,
                         f"Profile is incomplete - missing: {missing[0]}")
    return None


def check_recommendations(p):
    if not p["has_recommendations"]:
        return make_flag("Recommendations", -5,
                         "No recommendations or endorsements at all - "
                         "real profiles usually have at least one")
    return None


def check_name(p):
    if p["name_looks_generic"]:
        return make_flag("Name", -10,
                         "Name looks generic, fake, or mismatched with the "
                         "claimed role - judge this yourself from the profile")
    return None


CHECKS = (
    check_account_age,
    check_photo,
    check_activity,
    check_connections,
    check_job_offer,
    check_completeness,
    check_recommendations,
    check_name,
)

CLEAN_LABELS = {
    "Account age": "Account is old enough to be believable",
    "Profile photo": "Has a real profile photo",
    "Recent activity": "Active recently - posts/comments in the last 90 days",
    "Connections": "Healthy number of connections",
    "Job offer in first message": "No job offer pushed in the first message",
    "Profile completeness": "Profile is complete (headline, About, experience)",
    "Recommendations": "Has recommendations / endorsements",
    "Name": "Name looks genuine for the claimed role",
}


# ----------------------------------------------------------------------
# Scoring engine
# ----------------------------------------------------------------------

def score_profile(profile):
    """Run all eight checks; return score, verdict, flags and clean signals."""
    flags = []
    for check in CHECKS:
        flag = check(profile)
        if flag:
            flags.append(flag)
    # Build the clean-signals list from the checks that did NOT fire.
    fired = {f["signal"] for f in flags}
    clean = [CLEAN_LABELS[signal] for signal in (
        "Account age", "Profile photo", "Recent activity", "Connections",
        "Job offer in first message", "Profile completeness",
        "Recommendations", "Name") if signal not in fired]
    score = max(0, 100 + sum(f["points"] for f in flags))
    verdict, advice = next(
        (v, a) for threshold, v, a in VERDICTS if score >= threshold)
    return {
        "profile": profile,
        "score": score,
        "verdict": verdict,
        "advice": advice,
        "flags": flags,
        "clean": clean,
        "deductions": -sum(f["points"] for f in flags),
    }


# ----------------------------------------------------------------------
# Reports
# ----------------------------------------------------------------------

def verdict_word(score):
    return next(v for t, v, _ in VERDICTS if score >= t)


def print_terminal_report(result):
    p = result["profile"]
    title = f"{p['name']}" + (f" — {p['headline']}" if p["headline"] else "")
    print("=" * 60)
    print("  FAKE LINKEDIN PROFILE SPOTTER")
    print("=" * 60)
    print(f"  Profile       : {title}")
    print(f"  Trust score   : {result['score']}/100")
    print(f"  Verdict       : {result['verdict']} — {result['advice']}")
    print(f"  Red flags     : {len(result['flags'])}")
    print(f"  Clean signals : {len(result['clean'])}")
    print()
    print("  RED FLAGS (why each one fired)")
    if result["flags"]:
        for f in sorted(result["flags"], key=lambda x: x["points"]):
            print(f"    [{f['points']:>4}] {f['signal']}: {f['detail']}")
    else:
        print("    (none)")
    print()
    print("  CLEAN SIGNALS")
    if result["clean"]:
        for c in result["clean"]:
            print(f"    [+] {c}")
    else:
        print("    (none)")
    print()
    if p["note"]:
        print(f"  Note: {p['note']}")
    print("  Note: A score is a warning, not proof. Verify the person")
    print("        through a second channel before trusting them.")
    print("=" * 60)


HTML_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fake LinkedIn Profile Spotter — Report</title>
<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: #04081a; color: #e8f4ff; font-family: 'Segoe UI', Arial, Helvetica, sans-serif; padding: 32px 20px 48px; }
.wrap { max-width: 860px; margin: 0 auto; }
.kicker { color: #00e5ff; letter-spacing: 4px; font-size: 13px; font-weight: 700; text-align: center; }
h1 { font-size: 30px; letter-spacing: 2px; margin: 8px 0 4px; text-align: center; }
.sub { color: #8fb8d8; font-size: 14px; text-align: center; }
.score-box { text-align: center; margin: 30px 0 10px; }
.score { font-size: 84px; font-weight: 800; line-height: 1; }
.score small { font-size: 34px; color: #8fb8d8; }
.verdict { display: inline-block; margin-top: 14px; padding: 8px 22px; border-radius: 24px; font-size: 18px; font-weight: 800; letter-spacing: 2px; }
.v-low { background: rgba(46,213,115,.18); color: #7dedab; border: 1px solid #2ed573; }
.v-medium { background: rgba(255,211,42,.14); color: #ffe27a; border: 1px solid #ffd32a; }
.v-high { background: rgba(255,77,109,.16); color: #ff8ba0; border: 1px solid #ff4d6d; }
.advice { text-align: center; color: #cfe6ff; margin-top: 10px; font-size: 15px; }
.s-low .score { color: #2ed573; text-shadow: 0 0 24px rgba(46,213,115,.5); }
.s-medium .score { color: #ffd32a; text-shadow: 0 0 24px rgba(255,211,42,.5); }
.s-high .score { color: #ff4d6d; text-shadow: 0 0 24px rgba(255,77,109,.5); }
.section { margin-top: 30px; }
.section h2 { font-size: 17px; letter-spacing: 1px; margin-bottom: 12px; color: #bfe9ff; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { text-align: left; color: #8fb8d8; font-size: 12px; letter-spacing: 1px; padding: 10px 12px; border-bottom: 1px solid rgba(255,255,255,.14); }
td { padding: 10px 12px; border-bottom: 1px solid rgba(255,255,255,.07); vertical-align: top; }
.pts { font-weight: 800; white-space: nowrap; }
.p-neg { color: #ff8ba0; }
ul.clean { list-style: none; }
ul.clean li { padding: 8px 0 8px 26px; position: relative; border-bottom: 1px solid rgba(255,255,255,.07); }
ul.clean li:before { content: "\\2713"; position: absolute; left: 4px; color: #2ed573; font-weight: 800; }
.meta { background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.09); border-radius: 12px; padding: 16px 18px; margin-top: 26px; font-size: 14px; line-height: 1.8; }
.meta b { color: #bfe9ff; }
.footer { margin-top: 34px; text-align: center; color: #6d8aa5; font-size: 13px; line-height: 1.7; }
</style>
</head>
<body>
<div class="wrap">
  <div class="kicker">CYBERSECURITY PROJECT // CONTAINER</div>
  <h1>FAKE LINKEDIN PROFILE SPOTTER</h1>
  <div class="sub">$PROFILE_NAME &nbsp;•&nbsp; Generated $GENERATED</div>
  <div class="score-box $SCORE_CLASS">
    <div class="score">$SCORE<small>/100</small></div>
    <div><span class="verdict $VERDICT_CLASS">$VERDICT</span></div>
    <div class="advice">$ADVICE</div>
  </div>
  <div class="section">
    <h2>Red flags ($FLAG_COUNT) — why each one fired</h2>
    <table>
      <tr><th>SIGNAL</th><th>POINTS</th><th>WHY IT FIRED</th></tr>
      $FLAG_ROWS
    </table>
  </div>
  <div class="section">
    <h2>Clean signals ($CLEAN_COUNT)</h2>
    <ul class="clean">$CLEAN_ITEMS</ul>
  </div>
  <div class="meta">
    <b>Profile signals checked:</b> account age $AGE months &nbsp;•&nbsp; real photo: $PHOTO &nbsp;•&nbsp; posts in last 90 days: $POSTS &nbsp;•&nbsp; connections: $CONNECTIONS &nbsp;•&nbsp; job offer in first message: $OFFER &nbsp;•&nbsp; experience entries: $EXP &nbsp;•&nbsp; recommendations: $RECS &nbsp;•&nbsp; generic name: $GENERIC
  </div>
  <div class="footer">
    A trust score is a warning, not proof. Verify the person through a second channel before trusting them.<br>
    This tool uses only public signals you type in yourself — no scraping, no login, no private data.<br>
    $NOTE
  </div>
</div>
</body>
</html>
""")


def generate_html_report(results, out_path):
    """Build one HTML report; one block per profile, same numbers as terminal."""
    blocks = []
    for result in results:
        p = result["profile"]
        esc = html_lib.escape
        flag_rows = []
        for f in sorted(result["flags"], key=lambda x: x["points"]):
            flag_rows.append(
                f"<tr><td>{esc(f['signal'])}</td>"
                f"<td class=\"pts p-neg\">{f['points']}</td>"
                f"<td>{esc(f['detail'])}</td></tr>")
        if not flag_rows:
            flag_rows.append('<tr><td colspan="3">No red flags.</td></tr>')
        clean_items = "".join(
            f"<li>{esc(c)}</li>" for c in result["clean"]) or "<li>None.</li>"
        verdict_class = {"LOW RISK": "v-low", "MEDIUM RISK": "v-medium",
                         "HIGH RISK": "v-high"}[result["verdict"]]
        score_class = {"LOW RISK": "s-low", "MEDIUM RISK": "s-medium",
                       "HIGH RISK": "s-high"}[result["verdict"]]
        name = p["name"] + (f" — {p['headline']}" if p["headline"] else "")
        blocks.append(HTML_TEMPLATE.substitute(
            PROFILE_NAME=esc(name),
            GENERATED=date.today().isoformat(),
            SCORE=result["score"],
            VERDICT=result["verdict"],
            VERDICT_CLASS=verdict_class,
            SCORE_CLASS=score_class,
            ADVICE=esc(result["advice"]),
            FLAG_COUNT=len(result["flags"]),
            FLAG_ROWS="\n      ".join(flag_rows),
            CLEAN_COUNT=len(result["clean"]),
            CLEAN_ITEMS=clean_items,
            AGE=p["account_age_months"],
            PHOTO="yes" if p["has_real_photo"] else "no",
            POSTS=p["posts_last_90_days"],
            CONNECTIONS=p["connections"],
            OFFER="yes" if p["job_offer_first_message"] else "no",
            EXP=p["experience_entries"],
            RECS="yes" if p["has_recommendations"] else "no",
            GENERIC="yes" if p["name_looks_generic"] else "no",
            NOTE=esc(p["note"]) if p["note"] else "",
        ))
    Path(out_path).write_text("\n".join(blocks), encoding="utf-8")
    return out_path


# ----------------------------------------------------------------------
# Interactive mode
# ----------------------------------------------------------------------

def ask_yes_no(prompt, default=False):
    hint = "Y/n" if default else "y/N"
    try:
        answer = input(f"  {prompt} [{hint}]: ").strip().lower()
    except EOFError:
        return default
    if not answer:
        return default
    return answer in ("y", "yes")


def ask_int(prompt, default):
    try:
        answer = input(f"  {prompt} [{default}]: ").strip()
    except EOFError:
        return default
    if not answer:
        return default
    try:
        return max(0, int(answer))
    except ValueError:
        print(f"    (not a number - using {default})")
        return default


def ask_text(prompt, default=""):
    try:
        answer = input(f"  {prompt}: ").strip()
    except EOFError:
        return default
    return answer or default


def run_interactive():
    print("=" * 60)
    print("  FAKE LINKEDIN PROFILE SPOTTER — INTERACTIVE")
    print("  Type in only what is visible on the PUBLIC profile.")
    print("  Nothing is sent anywhere - everything stays on your computer.")
    print("=" * 60)
    raw = {}
    raw["name"] = ask_text("Profile name (as shown)")
    raw["headline"] = ask_text("Headline / role (as shown)")
    raw["account_age_months"] = ask_int("Account age in months", 12)
    raw["has_real_photo"] = ask_yes_no("Does it have a real profile photo?", True)
    raw["posts_last_90_days"] = ask_int("Posts/comments in the last 90 days", 0)
    raw["connections"] = ask_int("Connections count", 100)
    raw["job_offer_first_message"] = ask_yes_no(
        "Did they send a job offer in the FIRST message?", False)
    raw["has_headline"] = ask_yes_no("Does the profile have a headline?", True)
    raw["has_about"] = ask_yes_no("Does it have an About section?", True)
    raw["experience_entries"] = ask_int("How many experience entries?", 1)
    raw["has_recommendations"] = ask_yes_no(
        "Any recommendations or endorsements?", False)
    raw["name_looks_generic"] = ask_yes_no(
        "Does the name look generic, fake, or mismatched with the role?",
        False)
    print()
    return [normalise(raw)]


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(
        description="Fake LinkedIn Profile Spotter - trust score for public "
                    "LinkedIn profile signals (no scraping, no login).")
    p.add_argument("--demo", action="store_true",
                   help="Score the built-in fictional demo profile (default)")
    p.add_argument("--interactive", action="store_true",
                   help="Answer one question at a time for a profile")
    p.add_argument("--json", metavar="FILE",
                   help="Score profile(s) from a JSON file (one object or a list)")
    p.add_argument("--html", metavar="FILE",
                   help="Also write the report as an HTML file")
    return p.parse_args()


def main():
    args = parse_args()
    if args.interactive:
        profiles = run_interactive()
    elif args.json:
        profiles = load_profiles_from_json(args.json)
    else:
        profiles = [load_demo_profile()]

    results = [score_profile(p) for p in profiles]
    for i, result in enumerate(results):
        if i:
            print()
        print_terminal_report(result)
    if args.html:
        html_path = generate_html_report(results, args.html)
        print(f"  HTML report saved: {html_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
