#!/usr/bin/env python3
"""Holds each area of the repository to a line ceiling.

The project is meant to be read whole, so growth is a decision and
never drift. Every tracked file counts toward a ceiling except
vendored third-party material and vector data: a file matching no
named area lands in the last one, so a new directory or file type
cannot slip past. An area over its ceiling fails: the change either
gets smaller or raises the ceiling in the same commit, where a
reviewer sees it. An area SLACK lines or more under its ceiling
fails too, so a change that shrinks an area lowers the ceiling and
the saving cannot be spent silently later.

Run with --report to print the table, the form a pull request
description quotes.
"""

import os
import subprocess
import sys

SLACK = 100

# (area, git pathspecs, ceiling). The first two rows are everything
# a reader must hold to judge the proposal. The compiler is counted
# again inside the authoring tools, a ceiling of its own.
BUDGETS = (
    ("specification", ("spec/*.md",), 2900),
    ("reference implementation", ("python/bitlisp/*.py",), 3300),
    ("authoring tools", ("python/bitlisp_tools/*.py",), 3900),
    ("the compiler alone", ("python/bitlisp_tools/compiler.py",), 1300),
    ("puzzles", ("puzzles/*",), 700),
    ("tests", ("python/tests/*.py",), 10400),
    ("harnesses", ("tools/*.py", "ci/lint/*.py"), 3050),
    ("documents", ("*.md", ":!spec/*"), 6750),
)
EVERYTHING_ELSE = ("everything else", 400)
UNCOUNTED = ("tools/oracle/bitcoincore/*", "vectors/upstream/*", "vectors/*.json")


def tracked(root, pathspecs):
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", *pathspecs],
        check=True,
        capture_output=True,
        cwd=root,
    ).stdout
    return {name.decode() for name in out.split(b"\0") if name}


def lines(root, names):
    """Lines across the files as the working tree holds them. A
    symlink or a file deleted but not yet committed counts nothing,
    and a last line without its newline still counts."""
    total = 0
    for name in names:
        path = os.path.join(root, name)
        if os.path.isfile(path) and not os.path.islink(path):
            data = open(path, "rb").read()
            total += data.count(b"\n") + (not data.endswith(b"\n") and bool(data))
    return total


def main():
    root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    uncounted = tracked(root, UNCOUNTED)
    rest = tracked(root, ()) - uncounted
    rows = []
    for area, pathspecs, ceiling in BUDGETS:
        names = tracked(root, pathspecs) - uncounted
        rest -= names
        rows.append((area, lines(root, names), ceiling))
    rows.append((EVERYTHING_ELSE[0], lines(root, rest), EVERYTHING_ELSE[1]))

    report = "--report" in sys.argv[1:]
    failed = False
    for area, count, ceiling in rows:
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
