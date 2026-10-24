"""Skip opt-in live tests unless explicitly enabled."""

import os

import pytest


@pytest.fixture(autouse=True)
def offline_slow_tests(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("slow") is not None:
        monkeypatch.setenv("HF_HUB_OFFLINE", "1")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if os.environ.get("RUN_LIVE_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="live tests require RUN_LIVE_TESTS=1")
    for item in items:
        if item.get_closest_marker("live") is not None:
            item.add_marker(skip)
