import os
import pytest

from earnings_anatomy import (
    PUBLIC_DEMO_API_KEY,
    AsyncEarningsAnatomyClient,
    EarningsAnatomyClient,
    EarningsAnatomyError,
)

pytestmark = pytest.mark.skipif(
    os.getenv("EARNINGS_ANATOMY_RUN_E2E") != "1",
    reason="Set EARNINGS_ANATOMY_RUN_E2E=1 to run live end-to-end tests against earningsanatomy.com",
)


def test_e2e_sync_demo_latest_income_statement_and_403_pricing():
    with EarningsAnatomyClient() as client:
        stmt = client.get_latest_income_statement("AAPL")
        assert stmt["accession_number"]
        assert isinstance(stmt["total_revenue"], (int, float))
        assert isinstance(stmt["net_income"], (int, float))
        assert stmt["currency_code"] == "USD"
        assert stmt["revenue_units"]

        with pytest.raises(EarningsAnatomyError) as exc_403:
            client.demo_resolve_ticker("TSLA")
        assert exc_403.value.status_code == 403
        assert exc_403.value.code == "FORBIDDEN"
        assert exc_403.value.pricing_url == "https://earningsanatomy.com/pricing"
        assert "https://earningsanatomy.com/pricing" in exc_403.value.message


def test_e2e_sync_public_demo_key_ticker_resolution():
    with EarningsAnatomyClient(api_key=PUBLIC_DEMO_API_KEY) as client:
        res = client.resolve_ticker("GOOG")
        assert res["ticker"] == "GOOG"
        assert res["cik"] == "0001652044"


@pytest.mark.asyncio
async def test_e2e_async_demo_universe():
    async with AsyncEarningsAnatomyClient() as client:
        uni = await client.get_universe("1-trillion-club", limit=5)
        assert uni["slug"] == "1-trillion-club"
        assert len(uni["companies"]) > 0
