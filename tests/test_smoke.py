from agent_patterns import __version__
from agent_patterns.cli import main


def test_version():
    assert __version__ == "0.1.0"


def test_demo_runs_offline():
    assert main(["demo"]) == 0
