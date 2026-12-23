"""Register the pattern folders as importable packages for tests (see patterns_registry)."""

from agent_patterns.patterns_registry import register

register()


import claude_agent_sdk  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_live_queries(monkeypatch):
    """Fail any test that reaches a real Agent SDK query()."""

    def refuse(*args, **kwargs):
        raise AssertionError("live Agent SDK query() called from a test")

    monkeypatch.setattr(claude_agent_sdk, "query", refuse)
