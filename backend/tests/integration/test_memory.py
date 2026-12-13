"""Long-term memory: a currency named once is used in the user's next run."""

from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from scout.graph.builder import build_graph, make_serde, open_store
from scout.graph.memory import clean_currency, load_prefs, remembers, save_prefs
from tests.fakes.context import ScriptedModels, context_with, fake_settings, plan_for

DA_BLR = {"role": "Data Analyst", "location": "Bangalore", "country_code": "in"}


def models(parsed: dict[str, Any]) -> ScriptedModels:
    return ScriptedModels(
        {
            "intake": [parsed],
            "clarity": [{"clear": True, "refined": DA_BLR}],
            "plan": [plan_for(DA_BLR)],
        }
    )


async def run(store: InMemoryStore, parsed: dict[str, Any], **inputs: Any) -> dict[str, Any]:
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()), store=store)
    payload = {"raw_request": "Data Analyst, Bangalore"} | inputs
    config = {"configurable": {"thread_id": str(id(payload))}}
    return await graph.ainvoke(payload, config, context=context_with(models(parsed)))


async def test_named_currency_is_remembered_for_the_next_run() -> None:
    store = InMemoryStore()
    first = await run(store, DA_BLR | {"currency": "usd"}, user_id="sakshi")
    assert first["display_currency"] == "USD"
    assert first["currency_source"] == "request"
    assert "in your next runs" in first["brief_markdown"]
    assert await load_prefs(store, "sakshi") == {"currency": "USD"}

    second = await run(store, DA_BLR, user_id="sakshi")
    assert second["display_currency"] == "USD"
    assert second["currency_source"] == "memory"
    assert any("you chose before" in a for a in second["assumptions"])


async def test_request_beats_memory() -> None:
    store = InMemoryStore()
    await save_prefs(store, "sakshi", {"currency": "USD"})
    out = await run(store, DA_BLR | {"currency": "EUR"}, user_id="sakshi")
    assert out["display_currency"] == "EUR"
    assert await load_prefs(store, "sakshi") == {"currency": "EUR"}


async def test_anonymous_runs_neither_read_nor_write() -> None:
    store = InMemoryStore()
    await save_prefs(store, "anonymous", {"currency": "USD"})
    out = await run(store, DA_BLR | {"currency": "GBP"})
    assert out["display_currency"] == "GBP"
    assert "in your next runs" not in out["brief_markdown"]
    assert await store.asearch(("users",)) == []

    plain = await run(store, DA_BLR)
    assert plain.get("display_currency") is None


async def test_unknown_currency_stays_local_with_a_note() -> None:
    out = await run(InMemoryStore(), DA_BLR | {"currency": "XYZ"}, user_id="sakshi")
    assert out.get("display_currency") is None
    assert any("cannot be shown in XYZ" in a for a in out["assumptions"])


async def test_sqlite_store_survives_a_restart(tmp_path: Path) -> None:
    settings = fake_settings(checkpointer="sqlite", store_path=tmp_path / "memory.sqlite")
    async with open_store(settings) as store:
        await save_prefs(store, "sakshi", {"currency": "USD"})
    async with open_store(settings) as store:
        assert await load_prefs(store, "sakshi") == {"currency": "USD"}
        await save_prefs(store, "sakshi", {"currency": None})
        assert await load_prefs(store, "sakshi") == {}


def test_helpers() -> None:
    assert remembers("sakshi.p-1")
    assert not remembers("anonymous")
    assert not remembers("")
    assert not remembers(None)
    assert not remembers("has space")
    assert not remembers("x" * 65)
    assert clean_currency(" usd ") == "USD"
    assert clean_currency("XYZ") is None
    assert clean_currency(None) is None
