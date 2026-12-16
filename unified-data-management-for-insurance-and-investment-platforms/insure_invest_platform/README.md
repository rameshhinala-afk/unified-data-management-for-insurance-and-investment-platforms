# Unified Data Management for Insurance and Investment Platforms

Merges customer, policy, claim and investment data from two separate systems
into one view per customer.

## Run (Python 3.9 or newer, nothing to install)

    python app.py               # open http://127.0.0.1:8000
    python -m unittest

## Flow

    CSV files -> validate and match customers -> SQLite -> alerts -> web dashboard

| File | Job |
|---|---|
| sample_data/ | Made-up exports from both systems |
| database.py | Schema, import, customer matching |
| services.py | Unified view and alerts |
| app.py | Web dashboard |

## Rules
- Records are the same person only if email and birth date both match
- Renewal alert within 30 days, or past the date
- Alert for open claims, and for over 80% in one non-cash asset class
- Investors with no life policy are marked for advice follow-up

## Limits
A learning project. There is no login or encryption, so do not use real customer
data. Amounts assume a single currency and use floating-point numbers; a real
system needs exact decimals. Unmatched near-duplicates need manual review.
Rows removed from the CSV files stay in the database; delete platform.db to reset.
