#!/usr/bin/env python3
"""Holds each area of the repository to a line ceiling.

The project is meant to be read whole, so growth is a decision and
never drift. Each area below has a ceiling in lines, counted as
newline characters over its tracked files. An area over its ceiling
fails: the change either gets smaller or raises the ceiling in the
same commit, where a reviewer sees it. An area SLACK lines or more
under its ceiling fails too, so a change that shrinks an area
lowers the ceiling and the saving cannot be spent silently later.

Run with --report to print the table, the form a pull request
description quotes.
"""

import subprocess
import sys

SLACK = 100

# (area, git pathspecs, ceiling). The first two rows are everything
# a reader must hold to judge the proposal. The rest is tooling and
# evidence.
BUDGETS = (
    ("specification", ("spec/*.md",), 2900),
    ("reference implementation", ("python/bitlisp/*.py",), 3300),
    ("authoring tools", ("python/bitlisp_tools/*.py",), 3900),
    ("the compiler alone", ("python/bitlisp_tools/compiler.py",), 1300),
    ("puzzles", ("puzzles/*",), 700),
    ("tests", ("python/tests/*.py",), 10400),
    ("harnesses", ("tools/*.py", ":!tools/oracle/*", "ci/lint/*.py"), 3000),
    ("documents", ("*.md", ":!spec/*", ":!vectors/*", ":!tools/oracle/*"), 6500),
)


def lines(pathspecs):
    files = subprocess.run(
        ["git", "ls-files", "-z", "--", *pathspecs],
        check=True,
        capture_output=True,
    ).stdout.split(b"\0")
    return sum(open(name, "rb").read().count(b"\n") for name in files if name)


def main():
    report = "--report" in sys.argv[1:]
    failed = False
    for area, pathspecs, ceiling in BUDGETS:
        count = lines(pathspecs)
        if count > ceiling:
            verdict = f"over by {count - ceiling}: shrink it or raise the ceiling"
        elif ceiling - count >= SLACK:
            verdict = f"under by {ceiling - count}: lower the ceiling"
        else:
            verdict = ""
        failed = failed or bool(verdict)
        if report or verdict:
            print(f"{area:<26}{count:>7} of {ceiling:>6}  {verdict}".rstrip())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
