import httpx
import pytest

from earnings_anatomy import (
    PUBLIC_DEMO_API_KEY,
    AsyncEarningsAnatomyClient,
    EarningsAnatomyClient,
    EarningsAnatomyError,
)


def _mock_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    api_key = request.headers.get("x-api-key")

    if path == "/api/v1/demo/tickers/AAPL":
        return httpx.Response(
            200,
            json={"status": "success", "data": {"ticker": "AAPL", "cik": "0000320193", "name": "Apple Inc."}},
        )

    if path == "/api/v1/demo/companies/AAPL/latest-income-statement":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "accession_number": "0000320193-25-000001",
                    "form_type": "10-Q",
                    "total_revenue": 94930.0,
                    "net_income": 23636.0,
                    "diluted_eps": 1.53,
                    "revenue_units": "millions",
                    "currency_code": "USD",
                },
            },
        )

    if path == "/api/v1/demo/lists/1-trillion-club":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "slug": "1-trillion-club",
                    "name": "$1 Trillion Club",
                    "companies": [{"cik": "0000320193", "name": "Apple Inc.", "tickers": ["AAPL"]}],
                },
            },
        )

    if path == "/api/v1/demo/tickers/TSLA":
        return httpx.Response(
            403,
            json={
                "error": {
                    "code": "FORBIDDEN",
                    "message": "Ticker 'TSLA' is not available on the public demo tier.",
                    "pricing_url": "https://earningsanatomy.com/pricing",
                    "docs_url": "https://earningsanatomy.com/docs",
                    "request_id": "req_demo_403",
                }
            },
        )

    if path == "/api/v1/tickers/GOOG":
        assert api_key == PUBLIC_DEMO_API_KEY
        return httpx.Response(
            200,
            json={"status": "success", "data": {"ticker": "GOOG", "cik": "0001652044", "name": "Alphabet Inc."}},
        )

    if path == "/api/v1/tickers/NVDA":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"ticker": "NVDA", "cik": "0001045810", "name": "NVIDIA Corp"}},
        )

    if path == "/api/v1/tickers/EMPTY":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"ticker": "EMPTY", "cik": "0009999999", "name": "Empty Co"}},
        )

    if path == "/api/v1/companies/0001045810":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"cik": "0001045810", "name": "NVIDIA Corp", "tickers": ["NVDA"]}},
        )

    if path == "/api/v1/companies/0001045810/filings":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": [{"accession_number": "0001045810-25-000010", "form_type": "10-Q"}]},
        )

    if path == "/api/v1/companies/0009999999/filings":
        assert api_key == "ea_live_secret"
        return httpx.Response(200, json={"status": "success", "data": []})

    if path == "/api/v1/income-statements/0001045810-25-000010":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"accession_number": "0001045810-25-000010", "total_revenue": 35082.0}},
        )

    if path == "/api/v1/lists":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": [{"slug": "1-trillion-club", "company_count": 10}, {"slug": "sp500", "company_count": 500}]},
        )

    if path == "/api/v1/lists/sp500":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"slug": "sp500", "name": "S&P 500", "companies": []}},
        )

    if path == "/api/v1/companies/502":
        return httpx.Response(502, text="Bad Gateway")

    return httpx.Response(
        404,
        json={
            "error": {
                "code": "RESOURCE_NOT_FOUND",
                "message": "Resource not found.",
                "request_id": "req_test_404",
                "docs_url": "https://earningsanatomy.com/docs",
            }
        },
    )


def test_sync_demo_endpoints_and_fallbacks():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(transport=transport) as client:
        ticker = client.resolve_ticker("aapl")
        assert ticker["cik"] == "0000320193"

        stmt = client.get_latest_income_statement("AAPL")
        assert stmt["accession_number"] == "0000320193-25-000001"
        assert stmt["total_revenue"] == 94930.0
        assert stmt["diluted_eps"] == 1.53

        universe = client.get_universe("1-trillion-club", limit=500)
        assert universe["slug"] == "1-trillion-club"
        assert len(universe["companies"]) == 1


def test_sync_public_demo_api_key():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key=PUBLIC_DEMO_API_KEY, transport=transport) as client:
        res = client.resolve_ticker("GOOG")
    assert res["cik"] == "0001652044"


def test_sync_authenticated_endpoints_full_coverage():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as client:
        comp = client.get_company("0001045810")
        assert comp["name"] == "NVIDIA Corp"

        filings = client.list_filings("0001045810", limit=5)
        assert filings[0]["accession_number"] == "0001045810-25-000010"

        stmt = client.get_latest_income_statement("NVDA")
        assert stmt["total_revenue"] == 35082.0

        lists = client.list_universes()
        assert [item["slug"] for item in lists] == ["1-trillion-club", "sp500"]

        sp500 = client.get_universe("sp500")
        assert sp500["slug"] == "sp500"


def test_env_var_api_key_pickup(monkeypatch):
    monkeypatch.setenv("EARNINGS_ANATOMY_API_KEY", " ea_live_secret ")
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(transport=transport) as client:
        assert client.api_key == "ea_live_secret"
        assert client.resolve_ticker("NVDA")["cik"] == "0001045810"


def test_sync_missing_api_key_raises_with_pricing_url():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key="", transport=transport) as client:
        with pytest.raises(EarningsAnatomyError) as exc_info:
            client.get_latest_income_statement("NVDA")
    assert exc_info.value.code == "MISSING_API_KEY"
    assert exc_info.value.status_code == 401
    assert exc_info.value.pricing_url == "https://earningsanatomy.com/pricing"


def test_sync_empty_filings_raises_404():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as client:
        with pytest.raises(EarningsAnatomyError) as exc_info:
            client.get_latest_income_statement("EMPTY")
    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "RESOURCE_NOT_FOUND"


def test_sync_parses_structured_api_error_and_pricing_url():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as client:
        with pytest.raises(EarningsAnatomyError) as exc_404:
            client.get_company("9999999999")
        assert exc_404.value.status_code == 404
        assert exc_404.value.code == "RESOURCE_NOT_FOUND"
        assert exc_404.value.request_id == "req_test_404"

        with pytest.raises(EarningsAnatomyError) as exc_403:
            client.demo_resolve_ticker("TSLA")
        assert exc_403.value.status_code == 403
        assert exc_403.value.code == "FORBIDDEN"
        assert exc_403.value.pricing_url == "https://earningsanatomy.com/pricing"

        with pytest.raises(EarningsAnatomyError) as exc_502:
            client.get_company("502")
        assert exc_502.value.status_code == 502
        assert "Bad Gateway" in exc_502.value.message


@pytest.mark.asyncio
async def test_async_client_demo_and_authenticated():
    transport = httpx.MockTransport(_mock_handler)
    async with AsyncEarningsAnatomyClient(transport=transport) as demo_client:
        demo_ticker = await demo_client.resolve_ticker("AAPL")
        assert demo_ticker["cik"] == "0000320193"
        demo_stmt = await demo_client.demo_latest_income_statement("AAPL")
        assert demo_stmt["net_income"] == 23636.0
        demo_uni = await demo_client.get_universe("1-trillion-club")
        assert demo_uni["slug"] == "1-trillion-club"

    async with AsyncEarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as auth_client:
        comp = await auth_client.get_company("0001045810")
        assert comp["name"] == "NVIDIA Corp"
        nvda_stmt = await auth_client.get_latest_income_statement("NVDA")
        assert nvda_stmt["total_revenue"] == 35082.0
        lists = await auth_client.list_universes()
        assert len(lists) == 2
        sp500 = await auth_client.get_universe("sp500")
        assert sp500["slug"] == "sp500"
