"""Database schema and data import with customer matching."""
import csv
import sqlite3
from datetime import date
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL,
    birth_date TEXT NOT NULL, UNIQUE (email, birth_date));
CREATE TABLE IF NOT EXISTS source_ids (
    source TEXT, source_id TEXT, customer_id INTEGER NOT NULL REFERENCES customers,
    PRIMARY KEY (source, source_id));
CREATE TABLE IF NOT EXISTS policies (
    policy_no TEXT PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers,
    type TEXT, cover_amount REAL CHECK (cover_amount > 0),
    annual_premium REAL CHECK (annual_premium > 0), renewal_date TEXT);
CREATE TABLE IF NOT EXISTS claims (
    claim_no TEXT PRIMARY KEY, policy_no TEXT NOT NULL REFERENCES policies,
    amount REAL CHECK (amount > 0), status TEXT CHECK (status IN ('Open','Paid','Rejected')));
CREATE TABLE IF NOT EXISTS holdings (
    customer_id INTEGER NOT NULL REFERENCES customers, asset TEXT, asset_class TEXT,
    units REAL CHECK (units > 0), price REAL CHECK (price > 0),
    PRIMARY KEY (customer_id, asset));
"""


def connect(path=":memory:"):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def _rows(path):
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _link_customer(con, source, source_id, name, email, birth_date):
    """Match on email AND birth date, so one shared field alone never merges people."""
    email = email.strip().lower()
    birth_date = date.fromisoformat(birth_date.strip()).isoformat()
    con.execute("INSERT OR IGNORE INTO customers (name, email, birth_date) VALUES (?,?,?)",
                (name.strip().title(), email, birth_date))
    customer = con.execute("SELECT id FROM customers WHERE email = ? AND birth_date = ?",
                           (email, birth_date)).fetchone()["id"]
    con.execute("INSERT OR REPLACE INTO source_ids VALUES (?,?,?)", (source, source_id, customer))


def _customer_id(con, source, source_id):
    row = con.execute("SELECT customer_id FROM source_ids WHERE source = ? AND source_id = ?",
                      (source, source_id)).fetchone()
    if row is None:
        raise ValueError(f"unknown {source} customer {source_id}")
    return row["customer_id"]


def load_folder(con, folder):
    """Import all source files. Bad rows are reported and skipped."""
    folder, errors = Path(folder), []

    def each(filename, action):
        for line, row in enumerate(_rows(folder / filename), start=2):
            try:
                action(row)
            except (ValueError, KeyError, AttributeError, sqlite3.IntegrityError) as error:
                errors.append(f"{filename} line {line}: {error}")

    with con:
        each("insurance_customers.csv", lambda r: _link_customer(
            con, "insurance", r["customer_ref"], r["name"], r["email"], r["birth_date"]))
        each("investment_clients.csv", lambda r: _link_customer(
            con, "investment", r["client_id"], r["full_name"], r["email_address"], r["dob"]))
        each("policies.csv", lambda r: con.execute(
            "INSERT OR REPLACE INTO policies VALUES (?,?,?,?,?,?)",
            (r["policy_no"], _customer_id(con, "insurance", r["customer_ref"]), r["type"],
             float(r["cover_amount"]), float(r["annual_premium"]),
             date.fromisoformat(r["renewal_date"]).isoformat())))
        each("claims.csv", lambda r: con.execute(
            "INSERT INTO claims VALUES (?,?,?,?) ON CONFLICT (claim_no) DO UPDATE "
            "SET amount = excluded.amount, status = excluded.status",
            (r["claim_no"], r["policy_no"], float(r["amount"]), r["status"])))
        each("holdings.csv", lambda r: con.execute(
            "INSERT OR REPLACE INTO holdings VALUES (?,?,?,?,?)",
            (_customer_id(con, "investment", r["client_id"]), r["asset"], r["asset_class"],
             float(r["units"]), float(r["price"]))))
    return errors
