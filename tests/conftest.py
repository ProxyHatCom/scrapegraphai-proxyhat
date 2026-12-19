import pytest


@pytest.fixture(autouse=True)
def _gateway_dicts(monkeypatch):
    # These tests check the 0.2 gateway dict; test_local_forwarder.py turns the forwarder back on.
    monkeypatch.setenv("PROXYHAT_LOCAL_FORWARDER", "0")
