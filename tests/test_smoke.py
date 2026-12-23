from agent_patterns import __version__
from agent_patterns.cli import main


def test_version():
    assert __version__ == "0.1.0"


def test_demo_runs_offline(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "P1." in out and "not run" in out


def test_eval_without_live_is_a_dry_run(capsys):
    assert main(["eval", "p1", "--runs", "1", "--tasks", "t01,t02"]) == 0
    assert "Dry run only" in capsys.readouterr().out
