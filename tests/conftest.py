"""Shared fixtures. Real native binaries and containers are strictly opt-in."""

import os

import pytest

pytest_plugins = ["tests.fixtures.audio", "tests.fixtures.containers", "tests.fixtures.api", "tests.fixtures.storage"]


def pytest_addoption(parser):
    parser.addoption("--containers", action="store_true", help="Build and run the complete Docker stack")
    parser.addoption("--native", action="store_true", help="Run the locally prepared SAPI engines")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.get_closest_marker("containers"):
            if not config.getoption("--containers"):
                item.add_marker(pytest.mark.skip(reason="enable --containers"))
        elif item.get_closest_marker("integration"):
            if not config.getoption("--native") and os.getenv("REPLAY_INTEGRATION") != "1":
                item.add_marker(pytest.mark.skip(reason="enable --native"))
