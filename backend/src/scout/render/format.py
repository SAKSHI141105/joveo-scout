"""How numbers read in the brief. Every figure the reader sees passes through here."""

from __future__ import annotations

SYMBOLS: dict[str, str] = {
    "USD": "$",
    "CAD": "CA$",
    "AUD": "A$",
    "NZD": "NZ$",
    "SGD": "S$",
    "GBP": "£",
    "EUR": "€",
    "INR": "₹",
    "BRL": "R$",
    "MXN": "MX$",
    "ZAR": "R",
}

LAKH = 100_000
CRORE = 10_000_000


def _trim(value: float, places: int) -> str:
    text = f"{value:,.{places}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def money(value: float, currency: str) -> str:
    """₹7.5 lakh, ₹1.2 crore, $85,000, €52,500. Rounded to what a reader would quote."""
    code = currency.upper()
    if code == "INR":
        if value >= CRORE:
            return f"₹{_trim(value / CRORE, 2)} crore"
        if value >= LAKH:
            return f"₹{_trim(value / LAKH, 1)} lakh"
        return f"₹{round(value):,}"
    step = 500 if value >= 10_000 else 1
    rounded = round(value / step) * step
    symbol = SYMBOLS.get(code)
    return f"{symbol}{rounded:,}" if symbol else f"{rounded:,} {code}".strip()


def count(value: int) -> str:
    return f"{value:,}"


def percent(share: float) -> str:
    """0.42 -> 42%. Shares under one percent but above zero read as "under 1%"."""
    if 0 < share < 0.005:
        return "under 1%"
    return f"{round(share * 100)}%"


def days(value: float) -> str:
    n = round(value)
    return "1 day" if n == 1 else f"{n} days"
