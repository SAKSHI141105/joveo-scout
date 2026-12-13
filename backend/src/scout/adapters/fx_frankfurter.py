"""Exchange rates from Frankfurter: daily European Central Bank reference rates, free, no key.

One GET per run at most. A failure never stops the run: the caller keeps the local currency.
Rates are cached per process for the day they were published, so repeated runs make no calls.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from scout.logging import get_logger
from scout.ports.fx import FxError, FxQuote

log = get_logger(__name__)

BASE_URL = "https://api.frankfurter.dev/v1"
SOURCE = "Frankfurter (European Central Bank reference rates)"
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ATTEMPTS = 2


def parse_quote(body: Any, base: str, quote: str) -> FxQuote:
    if not isinstance(body, dict):
        raise FxError("The exchange rate service sent something unreadable.")
    rates = body.get("rates")
    rate = rates.get(quote) if isinstance(rates, dict) else None
    date = body.get("date")
    if str(body.get("base", "")).upper() != base:
        raise FxError("The exchange rate service answered for another currency.")
    if not isinstance(rate, int | float) or isinstance(rate, bool) or rate <= 0:
        raise FxError(f"The exchange rate service had no rate from {base} to {quote}.")
    if not isinstance(date, str) or not DATE.match(date):
        raise FxError("The exchange rate service sent no date for its rate.")
    return FxQuote(base=base, quote=quote, rate=float(rate), date=date, source=SOURCE)


class FrankfurterFx:
    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client
        self._cache: dict[tuple[str, str], FxQuote] = {}

    async def rate(self, base: str, quote: str) -> FxQuote:
        base, quote = base.upper(), quote.upper()
        if base == quote:
            raise FxError("No conversion is needed.")
        if cached := self._cache.get((base, quote)):
            return cached
        params = {"base": base, "symbols": quote}
        last: Exception | None = None
        for attempt in range(1, ATTEMPTS + 1):
            try:
                body = await self._get(params)
                result = parse_quote(body, base, quote)
            except FxError as exc:
                last = exc
                break
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("fx attempt %d failed: %s", attempt, type(exc).__name__)
                last = exc
                continue
            self._cache[(base, quote)] = result
            return result
        if isinstance(last, FxError):
            raise last
        raise FxError("The exchange rate service could not be reached.")

    async def _get(self, params: dict[str, str]) -> Any:
        url = f"{self._base_url}/latest"
        if self._client is not None:
            response = await self._client.get(url, params=params, timeout=self._timeout)
        else:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url, params=params)
        if response.status_code == 404:
            raise FxError("The exchange rate service does not know one of these currencies.")
        response.raise_for_status()
        return response.json()
