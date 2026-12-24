"""Command line entry point.

patterns demo                      render result tables from results/ (offline)
patterns estimate                  character-based cost estimate per pattern (offline)
patterns eval p1 [--runs 3]        print the plan and estimate (offline)
patterns eval p1 --live            run it (costs money; checks the ledger cap)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from agent_patterns.runner import DEV_MODEL

DESCRIPTION = "Agent patterns that show their evidence."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="patterns", description=DESCRIPTION)
    sub = parser.add_subparsers(dest="command")
    demo = sub.add_parser("demo", help="Render result tables from saved results (no API key).")
    demo.add_argument("--results-dir", type=Path, default=None)
    sub.add_parser("estimate", help="Offline cost estimate for the first 5 live runs per arm.")
    rg = sub.add_parser("regrade", help="Re-apply the current text grader to a saved sweep.")
    rg.add_argument("pattern", choices=["p1", "p5", "p2", "p2v2"])
    rg.add_argument("stem", help="Result file stem, e.g. 2026-12-23-haiku-sweep")
    rg.add_argument("--note", default="")
    rg.add_argument(
        "--corrections",
        type=Path,
        default=None,
        help="JSON of corrected expectations (made after seeing results).",
    )
    rg.add_argument("--exclude", default="", help="Comma-separated task ids to leave out.")
    hc = sub.add_parser("hookcheck", help="Live check of the P5 hook through the real CLI.")
    hc.add_argument("--live", action="store_true", help="Required: makes 2 real runs.")
    ev = sub.add_parser("eval", help="Plan (default) or run (--live) a pattern's eval.")
    ev.add_argument("pattern", choices=["p1", "p5", "p2", "p2v2"])
    ev.add_argument("--live", action="store_true", help="Make real API calls (costs money).")
    ev.add_argument("--model", default=DEV_MODEL)
    ev.add_argument("--runs", type=int, default=3, help="Runs per task per arm.")
    ev.add_argument("--tasks", default="", help="Comma-separated task ids (default: all).")
    ev.add_argument("--name", default="sweep", help="Result file name suffix.")
    ev.add_argument("--max-spend", type=float, default=None, help="Hard stop in USD.")
    ev.add_argument("--probe", action="store_true", help="Mark results as a probe (not headline).")
    ev.add_argument("--allow-over-2", action="store_true", help="Allow a sweep estimated > $2.")
    args = parser.parse_args(argv)

    if args.command == "demo":
        from agent_patterns import report

        print(report.render_all(args.results_dir or report.RESULTS_DIR))
        return 0
    if args.command == "estimate":
        from agent_patterns.patterns_registry import PATTERNS, PATTERNS_DIR, load

        for key, folder in PATTERNS.items():
            if not (PATTERNS_DIR / folder / "eval.py").exists():
                continue
            print(load(key, "eval").plan_text(DEV_MODEL, 3, None) + "\n")
        return 0
    if args.command == "regrade":
        import json

        from agent_patterns.patterns_registry import PATTERNS, PATTERNS_DIR
        from agent_patterns.regrade import regrade, subset
        from agent_patterns.report import RESULTS_DIR, render_study

        folder = PATTERNS[args.pattern]
        source = RESULTS_DIR / folder / f"{args.stem}.json"
        if args.exclude:
            doc, out = subset(source, args.exclude.split(","), args.note)
            print(render_study(folder, doc))
            print(f"wrote {out}")
            return 0
        corr = json.loads(args.corrections.read_text())["tasks"] if args.corrections else None
        doc, out = regrade(
            source,
            PATTERNS_DIR / folder / "tasks.jsonl",
            args.note,
            corr,
            "corrected" if corr else "regraded",
        )
        print(render_study(folder, doc))
        print(f"changed runs: {doc['changed_runs']}\nwrote {out}")
        return 0
    if args.command == "hookcheck":
        if not args.live:
            print("hookcheck makes 2 live runs (about $0.002 on Haiku); pass --live to run it.")
            return 0
        from agent_patterns.patterns_registry import load

        print(f"wrote {load('p5', 'eval').run_hook_check()}")
        return 0
    if args.command == "eval":
        from agent_patterns.patterns_registry import load

        mod = load(args.pattern, "eval")
        task_ids = [t for t in args.tasks.split(",") if t] or None
        if not args.live:
            print(mod.plan_text(args.model, args.runs, task_ids))
            return 0
        path = mod.run_live(
            model=args.model,
            runs_per_task=args.runs,
            task_ids=task_ids,
            name=args.name,
            allow_over_2=args.allow_over_2,
            probe=args.probe,
            max_spend=args.max_spend,
        )
        print(f"wrote {path}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
