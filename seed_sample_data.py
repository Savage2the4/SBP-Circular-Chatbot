"""
Run this once to create the database and populate it with a few sample
circulars, so you can test the whole pipeline before connecting to the
real database.

    python seed_sample_data.py
"""

import db

SAMPLE_CIRCULARS = [
    {
        "circular_number": "BPRD Circular No. 04 of 2025",
        "title": "Guidelines on Digital Onboarding of Customers",
        "issue_date": "2025-03-10",
        "category": "Banking Operations",
        "full_text": """
1. Introduction
This circular establishes the guidelines for digital onboarding of customers
by banks and microfinance institutions, in order to facilitate financial
inclusion while maintaining adequate customer due diligence standards.

2. Scope
These guidelines apply to all scheduled banks, microfinance banks, and
digital-only banking institutions licensed to operate within the country.

3. Requirements
3.1 Institutions must implement biometric verification for all digital
onboarding processes.
3.2 A maximum account limit of PKR 500,000 applies to accounts opened
purely through digital onboarding without in-person verification.
3.3 Institutions must retain onboarding records, including biometric and
video verification data, for a minimum of five years.

4. Reporting
Institutions must submit a quarterly compliance report summarizing digital
onboarding volumes and any flagged suspicious cases.
""",
    },
    {
        "circular_number": "BPRD Circular No. 09 of 2025",
        "title": "Revised Limits on Cash Withdrawal via Agent Banking",
        "issue_date": "2025-07-22",
        "category": "Agent Banking",
        "full_text": """
1. Purpose
This circular revises the daily and monthly cash withdrawal limits
applicable to agent banking transactions.

2. Revised Limits
2.1 Daily withdrawal limit per customer: PKR 50,000.
2.2 Monthly withdrawal limit per customer: PKR 300,000.
2.3 Agents must verify customer identity via biometric or OTP verification
for any single transaction exceeding PKR 25,000.

3. Applicability
These limits apply uniformly across all agent banking networks operated by
scheduled banks and microfinance banks.

4. Effective Date
These revised limits take effect 30 days from the date of issuance of this
circular.
""",
    },
    {
        "circular_number": "HRD Circular No. 02 of 2026",
        "title": "Summer Internship Program Policy",
        "issue_date": "2026-01-15",
        "category": "Human Resources",
        "full_text": """
1. Purpose
This circular sets out the policy governing the annual Summer Internship
Program for university students.

2. Eligibility
2.1 Applicants must be enrolled in an accredited university program with a
minimum CGPA of 2.5 out of 4.0.
2.2 Applications may be submitted through the general application portal or
through the internal employee-referral route.

3. Duration
The standard internship duration is eight weeks, beginning in June and
concluding in August each year.

4. Stipend
Interns are eligible for a monthly stipend as determined by HRD, disbursed
at the end of each calendar month of the internship.

5. Special Cases
5.1 Applicants with a documented discrepancy in academic records may be
considered under the Special Internship Program route, subject to HRD's
review and approval.
""",
    },
]


def main():
    db.init_db()

    if db.count() > 0:
        print(f"Database already has {db.count()} circular(s). "
              f"Skipping seed to avoid duplicates.")
        print("Drop the 'circulars' collection in MongoDB first if you want to reseed from scratch.")
        return

    for c in SAMPLE_CIRCULARS:
        new_id = db.add_circular(
            circular_number=c["circular_number"],
            title=c["title"],
            full_text=c["full_text"].strip(),
            issue_date=c["issue_date"],
            category=c["category"],
        )
        print(f"Added circular #{new_id}: {c['circular_number']} — {c['title']}")

    print(f"\nDone. {db.count()} circular(s) in the database.")
    print("Now run the app and click 'Sync Database' to index them.")


if __name__ == "__main__":
    main()
