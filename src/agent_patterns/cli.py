"""Command line entry point."""

import argparse

DESCRIPTION = "Agent patterns that show their evidence."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="patterns", description=DESCRIPTION)
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("demo", help="Run the offline demo from saved data (no API key).")
    args = parser.parse_args(argv)
    if args.command == "demo":
        print("demo: not built yet")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
