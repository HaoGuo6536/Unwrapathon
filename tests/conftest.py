"""Skip opt-in live tests unless explicitly enabled."""

import os

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if os.environ.get("RUN_LIVE_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="live tests require RUN_LIVE_TESTS=1")
    for item in items:
        if item.get_closest_marker("live") is not None:
            item.add_marker(skip)
