"""5-line quickstart: SEC 10-Q / 10-K to clean JSON using Earnings Anatomy."""

from earnings_anatomy import EarningsAnatomyClient

with EarningsAnatomyClient() as client:
    stmt = client.get_latest_income_statement("GOOG")
    print(stmt["form_type"], stmt["end_date"][:10], stmt["total_revenue"], stmt["net_income"], stmt["diluted_eps"])
