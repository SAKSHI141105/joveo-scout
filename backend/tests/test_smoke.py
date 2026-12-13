"""Smoke test: proves the package installs and imports, so CI has something real to run."""

import scout


def test_package_imports_with_version() -> None:
    assert scout.__version__ == "0.0.1"
