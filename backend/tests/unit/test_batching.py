import pytest

from scout.analysis.batching import batch_size_for, make_batches


def test_batch_size_from_token_budget() -> None:
    assert batch_size_for(12000) == 80
    assert batch_size_for(10**6) == 200  # capped
    assert batch_size_for(10) == 1  # never zero


def test_450_postings_make_six_batches() -> None:
    batches = make_batches(list(range(450)), 80)
    assert [len(b) for b in batches] == [80, 80, 80, 80, 80, 50]
    assert [x for b in batches for x in b] == list(range(450))


def test_empty_and_invalid() -> None:
    assert make_batches([], 80) == []
    with pytest.raises(ValueError):
        make_batches([1], 0)
