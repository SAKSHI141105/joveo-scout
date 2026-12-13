"""Long-term memory: small per-user preferences kept in a LangGraph Store.

The checkpointer remembers one run. The Store remembers a person across runs. Today it holds
one preference, the currency salaries are shown in. Only a run with a real user id reads or
writes it, so anonymous users never share a preference.
"""

from __future__ import annotations

import re
from typing import Any

from langgraph.store.base import BaseStore

from scout.domain.models import SUPPORTED_CURRENCIES

ANONYMOUS = "anonymous"
KEY = "preferences"
USER_ID = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def namespace(user_id: str) -> tuple[str, ...]:
    return ("users", user_id)


def remembers(user_id: str | None) -> bool:
    """True for a user id we may keep memory for."""
    return bool(user_id) and user_id != ANONYMOUS and bool(USER_ID.match(user_id or ""))


def clean_currency(value: Any) -> str | None:
    code = str(value or "").strip().upper()
    return code if code in SUPPORTED_CURRENCIES else None


async def load_prefs(store: BaseStore | None, user_id: str | None) -> dict[str, Any]:
    if store is None or not remembers(user_id):
        return {}
    item = await store.aget(namespace(user_id or ""), KEY)
    return dict(item.value) if item else {}


async def save_prefs(store: BaseStore | None, user_id: str | None, prefs: dict[str, Any]) -> bool:
    """Merge prefs into what is stored. A None value removes that preference."""
    if store is None or not remembers(user_id):
        return False
    current = await load_prefs(store, user_id)
    for key, value in prefs.items():
        if value is None:
            current.pop(key, None)
        else:
            current[key] = value
    await store.aput(namespace(user_id or ""), KEY, current)
    return True
