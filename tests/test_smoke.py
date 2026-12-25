from agent_patterns import __version__
from agent_patterns.cli import main


def test_version():
    assert __version__ == "0.1.0"


def test_demo_runs_offline(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "P1." in out and "P2 v2." in out and "P2 v1" in out and "P5." in out
    assert out.index("P2 v2.") < out.index("P2 v1")


def test_eval_without_live_is_a_dry_run(capsys):
    assert main(["eval", "p1", "--runs", "1", "--tasks", "t01,t02"]) == 0
    assert "Dry run only" in capsys.readouterr().out


def test_readme_tables_match_demo_output():
    """README result tables must be exactly what the report renders from results/."""
    from pathlib import Path

    from agent_patterns import report

    readme = (Path(__file__).parents[1] / "README.md").read_text()
    for study in report.STUDIES:
        table = report.render_study(study, report.latest_results(study))
        rows = [line for line in table.splitlines() if line.startswith("|")]
        # an earlier version split off the title and compared an empty string: always passed
        assert len(rows) >= 4, study
        assert "\n".join(rows) in readme, study


def test_frozen_task_files_are_unchanged():
    from pathlib import Path

    from agent_patterns.evalloop import frozen

    for tasks in (Path(__file__).parents[1] / "patterns").glob("*/tasks.jsonl"):
        if (tasks.parent / "FROZEN").exists():
            assert frozen(tasks), tasks


def test_readme_summary_matches_results():
    from pathlib import Path

    from agent_patterns import report

    readme = (Path(__file__).parents[1] / "README.md").read_text()
    summary = report.render_summary()
    assert len(summary.splitlines()) >= 7
    assert summary in readme
