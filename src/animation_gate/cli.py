"""Command line: ``python -m animation_gate check --units U --limits L --out DIR``."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from .check import run_check
from .errors import AnimGateError

EXIT_CODES = {"pass": 0, "advisory": 0, "fail": 1, "not_measured": 3}


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Exit codes: 0 pass, 1 fail, 2 input error, 3 not measured."""
    parser = argparse.ArgumentParser(prog="anim-gate")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check the clips of every unit")
    check.add_argument("--units", required=True)
    check.add_argument("--limits", required=True)
    check.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        report = run_check(Path(args.units), Path(args.limits), Path(args.out), datetime.now(UTC))
    except AnimGateError as exc:
        print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        return 2
    print(f"verdict: {report['verdict']}")
    print(report["summary"])
    return EXIT_CODES[report["verdict"]]
