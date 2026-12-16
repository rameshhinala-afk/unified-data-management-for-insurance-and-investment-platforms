"""Web dashboard. Run: python app.py, then open http://127.0.0.1:8000"""
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import database
import services

STYLE = """<style>
body{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#1f2933}
table{border-collapse:collapse;width:100%;margin-bottom:20px}
th,td{border:1px solid #ddd;padding:7px 10px;text-align:left}th{background:#f1f5f9}
.cards{display:flex;gap:12px;flex-wrap:wrap}.card{background:#eff6ff;border-radius:8px;padding:14px 22px}
.card b{display:block;font-size:1.5rem}.alert{color:#b45309}
</style>"""


def table(headers, rows):
    if not rows:
        return "<p>None</p>"
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def cards(items):
    return "<div class='cards'>" + "".join(
        f"<div class='card'>{name}<b>{value}</b></div>" for name, value in items) + "</div>"


def page(body):
    return (f"<!doctype html><meta charset='utf-8'><title>Unified Platform</title>{STYLE}"
            f"<h1>Insurance and Investment Platform</h1>{body}")


def home(con, search):
    customers = services.all_customers(con, search)
    rows = [[f"<a href='/customer?id={c['id']}'>{escape(c['name'])}</a>", len(c["policies"]),
             f"{c['total_cover']:,.0f}", f"{c['portfolio_value']:,.2f}", len(c["alerts"])]
            for c in customers]
    totals = cards([
        ("Customers", len(customers)),
        ("Annual premium", f"{sum(c['annual_premium'] for c in customers):,.0f}"),
        ("Assets", f"{sum(c['portfolio_value'] for c in customers):,.2f}"),
        ("Alerts", sum(len(c["alerts"]) for c in customers))])
    form = (f"<form><p><input name='q' value='{escape(search)}' placeholder='Search name'> "
            "<button>Search</button></p></form>")
    return page(totals + form + table(
        ["Customer", "Policies", "Cover", "Investments", "Alerts"], rows))


def detail(c):
    def clean(rows):
        return [[escape(str(v)) for v in row.values()] for row in rows]

    alerts = "".join(f"<li class='alert'>{escape(a)}</li>" for a in c["alerts"]) or "<li>None</li>"
    return page(
        f"<p><a href='/'>Back</a></p><h2>{escape(c['name'])}</h2>"
        f"<p>{escape(c['email'])} | Born {c['birth_date']}</p>"
        + cards([("Cover", f"{c['total_cover']:,.0f}"),
                 ("Annual premium", f"{c['annual_premium']:,.0f}"),
                 ("Investments", f"{c['portfolio_value']:,.2f}")])
        + f"<h3>Alerts</h3><ul>{alerts}</ul>"
        + "<h3>Policies</h3>"
        + table(["Number", "Type", "Cover", "Premium", "Renewal"], clean(c["policies"]))
        + "<h3>Claims</h3>"
        + table(["Claim", "Policy", "Amount", "Status"], clean(c["claims"]))
        + "<h3>Investments</h3>"
        + table(["Asset", "Class", "Units", "Price", "Value"], clean(c["holdings"])))


def make_server(con, port=8000):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            query = parse_qs(url.query)
            body = None
            if url.path == "/":
                body = home(con, query.get("q", [""])[0])
            elif url.path == "/customer":
                key = query.get("id", [""])[0]
                if key.isdecimal() and len(key) < 10:
                    customer = services.customer_view(con, int(key))
                    body = detail(customer) if customer else None
            if body is None:
                return self.send_error(404)
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    # No login yet, so accept connections from this computer only.
    return HTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    base = Path(__file__).parent
    con = database.connect(base / "platform.db")
    for problem in database.load_folder(con, base / "sample_data"):
        print("Skipped:", problem)
    server = make_server(con)
    print("Open http://127.0.0.1:8000  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
