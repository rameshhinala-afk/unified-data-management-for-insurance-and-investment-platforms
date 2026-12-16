"""Business logic: the unified customer view and alerts."""
from datetime import date


def _query(con, sql, args=()):
    return [dict(row) for row in con.execute(sql, args)]


def customer_view(con, customer_id, today=None):
    today = today or date.today()
    found = _query(con, "SELECT * FROM customers WHERE id = ?", (customer_id,))
    if not found:
        return None
    policies = _query(con, "SELECT policy_no, type, cover_amount, annual_premium, renewal_date "
                           "FROM policies WHERE customer_id = ?", (customer_id,))
    claims = _query(con, "SELECT c.* FROM claims c JOIN policies p USING (policy_no) "
                         "WHERE p.customer_id = ?", (customer_id,))
    holdings = _query(con, "SELECT asset, asset_class, units, price, ROUND(units * price, 2) "
                           "AS value FROM holdings WHERE customer_id = ?", (customer_id,))
    value = sum(h["value"] for h in holdings)

    allocation = {}
    for h in holdings:
        allocation[h["asset_class"]] = allocation.get(h["asset_class"], 0) + h["value"]
    allocation = {k: round(v / value * 100, 1) for k, v in allocation.items()}

    alerts = []
    for p in policies:
        days = (date.fromisoformat(p["renewal_date"]) - today).days
        if days < 0:
            alerts.append(f"{p['type']} policy {p['policy_no']} is past its renewal date")
        elif days <= 30:
            alerts.append(f"{p['type']} policy {p['policy_no']} renews in {days} days")
    alerts += [f"Claim {c['claim_no']} is open" for c in claims if c["status"] == "Open"]
    alerts += [f"{share}% of investments are in {name}"
               for name, share in allocation.items() if share > 80 and name != "Cash"]
    if holdings and not any(p["type"] == "Life" for p in policies):
        alerts.append("Investor without life cover: possible advice opportunity")

    return {
        **found[0], "policies": policies, "claims": claims, "holdings": holdings,
        "allocation": allocation, "alerts": alerts,
        "portfolio_value": round(value, 2),
        "total_cover": sum(p["cover_amount"] for p in policies),
        "annual_premium": sum(p["annual_premium"] for p in policies),
    }


def all_customers(con, search="", today=None):
    rows = _query(con, "SELECT id FROM customers WHERE instr(lower(name), lower(?)) > 0 "
                       "ORDER BY name", (search,))
    return [customer_view(con, row["id"], today) for row in rows]
