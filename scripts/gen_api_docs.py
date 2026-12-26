#!/usr/bin/env python3
"""Generate or check the ``docs/api`` module reference pages.

Thin wrapper: AST extraction and rendering live in
``golden_line.api_docs``; this file only parses the command line.
"""

from __future__ import annotations

import argparse
import sys

from golden_line.api_docs import GENERATED_MODULES, check_api_docs, write_api_docs


def build_parser() -> argparse.ArgumentParser:
    """The CLI accepts ``--check`` and the standard ``--help`` option."""

    parser = argparse.ArgumentParser(
        prog="gen_api_docs.py",
        description="Generate or validate docs/api module reference pages.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if committed docs/api pages are stale instead of writing",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.check:
        problems = check_api_docs()
        if problems:
            for problem in problems:
                print(f"FAIL {problem}")
            return 1
        print(f"PASS API docs: {len(GENERATED_MODULES) + 1} generated pages current")
        return 0
    paths = write_api_docs()
    print(f"generated {len(paths)} API pages under {paths[0].parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
