# earnings-anatomy

Official Python client for the [Earnings Anatomy Developer REST API](https://earningsanatomy.com/docs) — turn SEC `10-K` and `10-Q` filings into clean, tag-normalized JSON without parsing raw XBRL.

## Install

```bash
pip install earnings-anatomy
```

## 5-Line Quickstart: SEC 10-Q / 10-K to Clean JSON

Works immediately without signup using the public demo tier (`AAPL`, `GOOG`, `GOOGL`, `MSFT`; IP rate-limited to **5 req/min, 20 req/day**):

```python
from earnings_anatomy import EarningsAnatomyClient

with EarningsAnatomyClient() as client:
    stmt = client.get_latest_income_statement("GOOG")
    print(stmt["form_type"], stmt["end_date"][:10], stmt["total_revenue"], stmt["net_income"], stmt["diluted_eps"])
```

Or pass `api_key="ea_demo_public_readonly"` explicitly to test the standard `/api/v1/*` endpoints on sample companies, or use your personal `ea_live_...` key from [earningsanatomy.com/account/api-keys](https://earningsanatomy.com/account/api-keys) for all SEC-filing companies:

```python
from earnings_anatomy import EarningsAnatomyClient

with EarningsAnatomyClient(api_key="ea_live_your_secret_key_here") as client:
    stmt = client.get_latest_income_statement("NVDA")
    print(stmt["total_revenue"], stmt["gross_profit"], stmt["operating_income"], stmt["net_income"])
```

`EARNINGS_ANATOMY_API_KEY` is also read automatically from the environment when `api_key` is omitted.

## Key Income Statement Fields

- **Metadata:** `accession_number`, `form_type`, `filing_date`, `start_date`, `end_date`, `period_in_months`
- **Currency & Units:** `currency`, `currency_code`, `usd_conversion_rate`, `revenue_units`
- **Metrics:** `total_revenue`, `cost_of_revenue`, `gross_profit`, `total_operating_expenses`, `operating_income`, `income_before_taxes`, `income_tax_expense`, `net_income`, `basic_eps`, `diluted_eps`

## Async Client

```python
from earnings_anatomy import AsyncEarningsAnatomyClient

async with AsyncEarningsAnatomyClient(api_key="ea_live_...") as client:
    ticker = await client.resolve_ticker("GOOG")
    filings = await client.list_filings(ticker["cik"], limit=5)
    stmt = await client.get_income_statement(filings[0]["accession_number"])
```

## Links

- Developer Docs: https://earningsanatomy.com/docs
- OpenAPI Schema: https://earningsanatomy.com/api/openapi.json
- `llms.txt`: https://earningsanatomy.com/llms.txt
- Official MCP Server: https://github.com/earningsanatomy/earnings-anatomy-mcp
