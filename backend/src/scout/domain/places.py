"""Map a typed location to an Adzuna country code without a language model.

Used when the model is unavailable, and to read the answer to "which location should I
use?". It knows country names and common cities in the countries Adzuna covers. It is a
lookup table, so it can only say yes for places it lists; anything else returns None and
the agent asks or stops as before.
"""

from __future__ import annotations

import re

from scout.domain.models import ADZUNA_COUNTRIES, COUNTRY_NAMES

COUNTRY_ALIASES: dict[str, str] = {
    **{name.lower().removeprefix("the "): code for code, name in COUNTRY_NAMES.items()},
    **{code: code for code in ADZUNA_COUNTRIES if code != "in"},  # "in" is also a word
    "uk": "gb",
    "u.k.": "gb",
    "great britain": "gb",
    "britain": "gb",
    "england": "gb",
    "scotland": "gb",
    "wales": "gb",
    "usa": "us",
    "u.s.": "us",
    "u.s.a.": "us",
    "united states of america": "us",
    "america": "us",
    "bharat": "in",
    "holland": "nl",
    "deutschland": "de",
}

CITIES: dict[str, str] = {
    # India
    "bangalore": "in", "bengaluru": "in", "mumbai": "in", "bombay": "in", "delhi": "in",
    "new delhi": "in", "delhi ncr": "in", "ncr": "in", "gurgaon": "in", "gurugram": "in",
    "noida": "in", "pune": "in", "hyderabad": "in", "chennai": "in", "madras": "in",
    "kolkata": "in", "calcutta": "in", "ahmedabad": "in", "jaipur": "in", "kochi": "in",
    "cochin": "in", "chandigarh": "in", "indore": "in", "coimbatore": "in", "vellore": "in",
    "thiruvananthapuram": "in", "trivandrum": "in", "nagpur": "in", "lucknow": "in",
    "bhubaneswar": "in", "visakhapatnam": "in", "mysore": "in", "mysuru": "in",
    # United States, cities and states
    "new york": "us", "new york city": "us", "nyc": "us", "san francisco": "us",
    "los angeles": "us", "seattle": "us", "austin": "us", "dallas": "us", "houston": "us",
    "san antonio": "us", "chicago": "us", "boston": "us", "atlanta": "us", "denver": "us",
    "miami": "us", "phoenix": "us", "san jose": "us", "san diego": "us", "philadelphia": "us",
    "texas": "us", "california": "us", "florida": "us", "illinois": "us", "georgia": "us",
    "massachusetts": "us", "colorado": "us", "arizona": "us", "new jersey": "us",
    "washington dc": "us", "washington, dc": "us",
    # United Kingdom
    "london": "gb", "manchester": "gb", "birmingham": "gb", "leeds": "gb", "bristol": "gb",
    "edinburgh": "gb", "glasgow": "gb", "liverpool": "gb", "cambridge": "gb", "oxford": "gb",
    "cardiff": "gb", "belfast": "gb",
    # Australia and New Zealand
    "sydney": "au", "melbourne": "au", "brisbane": "au", "perth": "au", "adelaide": "au",
    "canberra": "au", "auckland": "nz", "wellington": "nz", "christchurch": "nz",
    # Canada
    "toronto": "ca", "vancouver": "ca", "montreal": "ca", "calgary": "ca", "ottawa": "ca",
    # Europe
    "berlin": "de", "munich": "de", "hamburg": "de", "frankfurt": "de", "paris": "fr",
    "lyon": "fr", "amsterdam": "nl", "rotterdam": "nl", "madrid": "es", "barcelona": "es",
    "milan": "it", "rome": "it", "vienna": "at", "brussels": "be", "zurich": "ch",
    "geneva": "ch", "warsaw": "pl", "krakow": "pl",
    # Elsewhere
    "singapore": "sg", "johannesburg": "za", "cape town": "za", "sao paulo": "br",
    "rio de janeiro": "br", "mexico city": "mx",
}  # fmt: skip


def _key(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip(" .")).replace("\u2019", "'")


def resolve_location(text: str) -> tuple[str, str] | None:
    """Return (place to search, country code) for a location Adzuna covers, else None.

    "Bangalore, India" gives ("Bangalore", "in"); "London" gives ("London", "gb");
    "India" gives ("India", "in"). A named country wins over the city table, and the
    country part is dropped from the place, since Adzuna already searches inside it.
    """
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        return None
    whole = _key(text)
    if whole in CITIES:
        return text.strip(), CITIES[whole]
    for i in range(len(parts) - 1, -1, -1):
        code = COUNTRY_ALIASES.get(_key(parts[i]))
        if code:
            rest = parts[:i] + parts[i + 1 :]
            return (", ".join(rest) if rest else parts[i]), code
    for part in parts:
        if code := CITIES.get(_key(part)):
            return ", ".join(parts), code
    return None
