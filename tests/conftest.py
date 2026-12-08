"""Tests that need the market-data lake are reported as SKIPPED (not passed, not failed) when it is absent.

The data (vendor bars, several GB) is not in this repository. Only a missing file under data/ is treated
this way; any other error still fails the test.
"""
import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if call.excinfo is not None and call.excinfo.errisinstance(FileNotFoundError):
        missing = str(getattr(call.excinfo.value, "filename", "") or "")
        if "/data/" in missing:
            rep.outcome = "skipped"
            rep.longrepr = (str(item.path), item.location[1] or 0, f"Skipped: market data not present ({missing.split('/data/')[-1]})")
