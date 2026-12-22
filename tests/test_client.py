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

    if path == "/api/v1/companies/0001045810/filings":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": [{"accession_number": "0001045810-25-000010", "form_type": "10-Q"}]},
        )

    if path == "/api/v1/income-statements/0001045810-25-000010":
        assert api_key == "ea_live_secret"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"accession_number": "0001045810-25-000010", "total_revenue": 35082.0}},
        )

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


def test_sync_demo_latest_income_statement_requires_no_key():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(transport=transport) as client:
        stmt = client.get_latest_income_statement("AAPL")
    assert stmt["accession_number"] == "0000320193-25-000001"
    assert stmt["total_revenue"] == 94930.0
    assert stmt["diluted_eps"] == 1.53


def test_sync_public_demo_api_key():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key=PUBLIC_DEMO_API_KEY, transport=transport) as client:
        res = client.resolve_ticker("GOOG")
    assert res["cik"] == "0001652044"


def test_sync_authenticated_latest_income_statement_workflow():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as client:
        stmt = client.get_latest_income_statement("NVDA")
    assert stmt["accession_number"] == "0001045810-25-000010"
    assert stmt["total_revenue"] == 35082.0


def test_sync_missing_api_key_raises_for_non_demo_ticker():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(transport=transport) as client:
        with pytest.raises(EarningsAnatomyError) as exc_info:
            client.get_latest_income_statement("NVDA")
    assert exc_info.value.code == "MISSING_API_KEY"
    assert exc_info.value.status_code == 401


def test_sync_parses_structured_api_error():
    transport = httpx.MockTransport(_mock_handler)
    with EarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as client:
        with pytest.raises(EarningsAnatomyError) as exc_info:
            client.get_company("9999999999")
    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "RESOURCE_NOT_FOUND"
    assert exc_info.value.request_id == "req_test_404"


@pytest.mark.asyncio
async def test_async_client_demo_and_authenticated():
    transport = httpx.MockTransport(_mock_handler)
    async with AsyncEarningsAnatomyClient(transport=transport) as demo_client:
        demo_stmt = await demo_client.demo_latest_income_statement("AAPL")
    assert demo_stmt["net_income"] == 23636.0

    async with AsyncEarningsAnatomyClient(api_key="ea_live_secret", transport=transport) as auth_client:
        nvda_stmt = await auth_client.get_latest_income_statement("NVDA")
    assert nvda_stmt["total_revenue"] == 35082.0
