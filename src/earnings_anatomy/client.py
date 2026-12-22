"""Sync and async HTTP clients for the Earnings Anatomy Developer REST API."""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx

DEFAULT_BASE_URL = "https://earningsanatomy.com/api/v1"
PUBLIC_DEMO_API_KEY = "ea_demo_public_readonly"
DEMO_TICKERS = frozenset({"AAPL", "GOOG", "GOOGL", "MSFT"})


class EarningsAnatomyError(Exception):
    """Raised when the Earnings Anatomy API returns an error or auth is missing."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 0,
        code: str = "API_ERROR",
        request_id: Optional[str] = None,
        docs_url: Optional[str] = None,
        pricing_url: Optional[str] = None,
        details: Optional[list[dict[str, Any]]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.request_id = request_id
        self.docs_url = docs_url
        self.pricing_url = pricing_url
        self.details = details

    def __str__(self) -> str:
        prefix = f"[{self.status_code} {self.code}] " if self.status_code else f"[{self.code}] "
        return f"{prefix}{self.message}"


def _build_headers(api_key: Optional[str]) -> dict[str, str]:
    headers = {
        "Accept": "application/json",
        "User-Agent": "earnings-anatomy-python/0.1.1",
    }
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


def _parse_response(resp: httpx.Response) -> Any:
    try:
        payload = resp.json()
    except Exception:
        payload = None

    if resp.is_error:
        if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
            err = payload["error"]
            raise EarningsAnatomyError(
                str(err.get("message") or resp.reason_phrase or "Request failed"),
                status_code=resp.status_code,
                code=str(err.get("code") or "API_ERROR"),
                request_id=err.get("request_id") or resp.headers.get("x-request-id"),
                docs_url=err.get("docs_url"),
                pricing_url=err.get("pricing_url"),
                details=err.get("details"),
            )
        detail = payload.get("detail") if isinstance(payload, dict) else resp.text
        raise EarningsAnatomyError(
            str(detail or resp.reason_phrase or f"HTTP {resp.status_code}"),
            status_code=resp.status_code,
            request_id=resp.headers.get("x-request-id"),
        )

    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload


def _require_api_key(api_key: Optional[str]) -> None:
    if not api_key:
        raise EarningsAnatomyError(
            "An API key is required for this endpoint. Pass api_key=... or set "
            "EARNINGS_ANATOMY_API_KEY (subscribe at https://earningsanatomy.com/pricing), "
            "or use demo_latest_income_statement() / ea_demo_public_readonly for AAPL/GOOG/GOOGL/MSFT.",
            status_code=401,
            code="MISSING_API_KEY",
            docs_url="https://earningsanatomy.com/account/api-keys",
            pricing_url="https://earningsanatomy.com/pricing",
        )


class EarningsAnatomyClient:
    """Synchronous client for the Earnings Anatomy REST API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        resolved_key = (
            api_key if api_key is not None else os.getenv("EARNINGS_ANATOMY_API_KEY", "")
        ).strip() or None
        self.api_key = resolved_key
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            headers=_build_headers(self.api_key),
            timeout=timeout,
            transport=transport,
        )

    def __enter__(self) -> "EarningsAnatomyClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def demo_resolve_ticker(self, ticker: str) -> dict[str, Any]:
        clean = ticker.strip().upper()
        return _parse_response(self._client.get(f"/demo/tickers/{clean}"))

    def demo_latest_income_statement(self, ticker: str = "AAPL") -> dict[str, Any]:
        clean = ticker.strip().upper()
        return _parse_response(
            self._client.get(f"/demo/companies/{clean}/latest-income-statement")
        )

    def demo_get_universe(
        self, slug: str = "1-trillion-club", *, skip: int = 0, limit: int = 25
    ) -> dict[str, Any]:
        clean = slug.strip().lower()
        return _parse_response(
            self._client.get(f"/demo/lists/{clean}", params={"skip": skip, "limit": limit})
        )

    def resolve_ticker(self, ticker: str) -> dict[str, Any]:
        clean = ticker.strip().upper()
        if not self.api_key and clean in DEMO_TICKERS:
            return self.demo_resolve_ticker(clean)
        _require_api_key(self.api_key)
        return _parse_response(self._client.get(f"/tickers/{clean}"))

    def get_company(self, cik: str) -> dict[str, Any]:
        _require_api_key(self.api_key)
        return _parse_response(self._client.get(f"/companies/{cik.strip()}"))

    def list_filings(self, cik: str, *, limit: int = 50) -> list[dict[str, Any]]:
        _require_api_key(self.api_key)
        return _parse_response(
            self._client.get(f"/companies/{cik.strip()}/filings", params={"limit": limit})
        )

    def get_income_statement(self, accession_number: str) -> dict[str, Any]:
        _require_api_key(self.api_key)
        return _parse_response(
            self._client.get(f"/income-statements/{accession_number.strip()}")
        )

    def get_latest_income_statement(self, ticker: str) -> dict[str, Any]:
        clean = ticker.strip().upper()
        if not self.api_key and clean in DEMO_TICKERS:
            return self.demo_latest_income_statement(clean)
        _require_api_key(self.api_key)
        resolved = self.resolve_ticker(clean)
        filings = self.list_filings(resolved["cik"], limit=1)
        if not filings:
            raise EarningsAnatomyError(
                f"No filings found for ticker '{clean}'.",
                status_code=404,
                code="RESOURCE_NOT_FOUND",
            )
        return self.get_income_statement(filings[0]["accession_number"])

    def list_universes(self, *, skip: int = 0, limit: int = 50) -> list[dict[str, Any]]:
        _require_api_key(self.api_key)
        return _parse_response(
            self._client.get("/lists", params={"skip": skip, "limit": limit})
        )

    def get_universe(
        self, slug: str, *, skip: int = 0, limit: int = 100
    ) -> dict[str, Any]:
        clean = slug.strip().lower()
        if not self.api_key and clean == "1-trillion-club":
            return self.demo_get_universe(clean, skip=skip, limit=min(limit, 100))
        _require_api_key(self.api_key)
        return _parse_response(
            self._client.get(f"/lists/{clean}", params={"skip": skip, "limit": limit})
        )


class AsyncEarningsAnatomyClient:
    """Asynchronous client for the Earnings Anatomy REST API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        resolved_key = (
            api_key if api_key is not None else os.getenv("EARNINGS_ANATOMY_API_KEY", "")
        ).strip() or None
        self.api_key = resolved_key
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=_build_headers(self.api_key),
            timeout=timeout,
            transport=transport,
        )

    async def __aenter__(self) -> "AsyncEarningsAnatomyClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def demo_resolve_ticker(self, ticker: str) -> dict[str, Any]:
        clean = ticker.strip().upper()
        return _parse_response(await self._client.get(f"/demo/tickers/{clean}"))

    async def demo_latest_income_statement(self, ticker: str = "AAPL") -> dict[str, Any]:
        clean = ticker.strip().upper()
        return _parse_response(
            await self._client.get(f"/demo/companies/{clean}/latest-income-statement")
        )

    async def demo_get_universe(
        self, slug: str = "1-trillion-club", *, skip: int = 0, limit: int = 25
    ) -> dict[str, Any]:
        clean = slug.strip().lower()
        return _parse_response(
            await self._client.get(f"/demo/lists/{clean}", params={"skip": skip, "limit": limit})
        )

    async def resolve_ticker(self, ticker: str) -> dict[str, Any]:
        clean = ticker.strip().upper()
        if not self.api_key and clean in DEMO_TICKERS:
            return await self.demo_resolve_ticker(clean)
        _require_api_key(self.api_key)
        return _parse_response(await self._client.get(f"/tickers/{clean}"))

    async def get_company(self, cik: str) -> dict[str, Any]:
        _require_api_key(self.api_key)
        return _parse_response(await self._client.get(f"/companies/{cik.strip()}"))

    async def list_filings(self, cik: str, *, limit: int = 50) -> list[dict[str, Any]]:
        _require_api_key(self.api_key)
        return _parse_response(
            await self._client.get(f"/companies/{cik.strip()}/filings", params={"limit": limit})
        )

    async def get_income_statement(self, accession_number: str) -> dict[str, Any]:
        _require_api_key(self.api_key)
        return _parse_response(
            await self._client.get(f"/income-statements/{accession_number.strip()}")
        )

    async def get_latest_income_statement(self, ticker: str) -> dict[str, Any]:
        clean = ticker.strip().upper()
        if not self.api_key and clean in DEMO_TICKERS:
            return await self.demo_latest_income_statement(clean)
        _require_api_key(self.api_key)
        resolved = await self.resolve_ticker(clean)
        filings = await self.list_filings(resolved["cik"], limit=1)
        if not filings:
            raise EarningsAnatomyError(
                f"No filings found for ticker '{clean}'.",
                status_code=404,
                code="RESOURCE_NOT_FOUND",
            )
        return await self.get_income_statement(filings[0]["accession_number"])

    async def list_universes(self, *, skip: int = 0, limit: int = 50) -> list[dict[str, Any]]:
        _require_api_key(self.api_key)
        return _parse_response(
            await self._client.get("/lists", params={"skip": skip, "limit": limit})
        )

    async def get_universe(
        self, slug: str, *, skip: int = 0, limit: int = 100
    ) -> dict[str, Any]:
        clean = slug.strip().lower()
        if not self.api_key and clean == "1-trillion-club":
            return await self.demo_get_universe(clean, skip=skip, limit=min(limit, 100))
        _require_api_key(self.api_key)
        return _parse_response(
            await self._client.get(f"/lists/{clean}", params={"skip": skip, "limit": limit})
        )
