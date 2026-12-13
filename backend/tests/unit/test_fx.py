"""Frankfurter adapter and salary conversion, with no network."""

import httpx
import pytest
import respx

from scout.adapters.fx_frankfurter import BASE_URL, FrankfurterFx, parse_quote
from scout.analysis.salary import convert_salary
from scout.domain.analysis import SalaryStats
from scout.ports.fx import FxError

URL = f"{BASE_URL}/latest"
GOOD = {"amount": 1.0, "base": "INR", "date": "2026-12-11", "rates": {"USD": 0.0118}}


@respx.mock
async def test_rate_is_read_and_cached() -> None:
    route = respx.get(URL).mock(return_value=httpx.Response(200, json=GOOD))
    fx = FrankfurterFx()
    quote = await fx.rate("inr", "usd")
    assert (quote.base, quote.quote, quote.rate, quote.date) == ("INR", "USD", 0.0118, "2026-12-11")
    assert route.calls.last.request.url.params["symbols"] == "USD"
    await fx.rate("INR", "USD")
    assert route.call_count == 1


@respx.mock
async def test_server_error_is_retried_once() -> None:
    route = respx.get(URL).mock(side_effect=[httpx.Response(503), httpx.Response(200, json=GOOD)])
    assert (await FrankfurterFx().rate("INR", "USD")).rate == 0.0118
    assert route.call_count == 2


@respx.mock
async def test_unreachable_gives_a_plain_error() -> None:
    respx.get(URL).mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(FxError, match="could not be reached"):
        await FrankfurterFx().rate("INR", "USD")


@respx.mock
async def test_unknown_currency_is_not_retried() -> None:
    route = respx.get(URL).mock(return_value=httpx.Response(404, json={"message": "not found"}))
    with pytest.raises(FxError, match="does not know"):
        await FrankfurterFx().rate("INR", "XYZ")
    assert route.call_count == 1


async def test_same_currency_needs_no_call() -> None:
    with pytest.raises(FxError):
        await FrankfurterFx().rate("USD", "USD")


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"base": "EUR", "date": "2026-12-11", "rates": {"USD": 1.1}},
        {"base": "INR", "date": "2026-12-11", "rates": {}},
        {"base": "INR", "date": "2026-12-11", "rates": {"USD": 0}},
        {"base": "INR", "date": "2026-12-11", "rates": {"USD": "0.01"}},
        {"base": "INR", "date": "2026-12-11", "rates": {"USD": True}},
        {"base": "INR", "date": "yesterday", "rates": {"USD": 0.0118}},
    ],
)
def test_bad_bodies_are_refused(body: object) -> None:
    with pytest.raises(FxError):
        parse_quote(body, "INR", "USD")


def test_convert_salary_scales_money_only() -> None:
    stats = SalaryStats(
        currency="INR",
        n_disclosed=12,
        median=1_000_000,
        p25=800_000,
        p75=1_200_000,
        minimum=500_000,
        maximum=2_000_000,
        band_available=True,
    )
    out = convert_salary(stats, 0.012, "USD", "2026-12-11", "test")
    assert out.currency == "USD"
    assert (out.median, out.p25, out.p75) == pytest.approx((12_000, 9_600, 14_400))
    assert (out.minimum, out.maximum) == pytest.approx((6_000, 24_000))
    assert out.n_disclosed == 12
    assert (out.converted_from, out.fx_rate, out.fx_date) == ("INR", 0.012, "2026-12-11")


def test_convert_keeps_missing_figures_missing() -> None:
    out = convert_salary(SalaryStats(currency="INR"), 0.012, "USD", "2026-12-11", "test")
    assert out.median is None
    assert out.minimum is None
