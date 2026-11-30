#!/usr/bin/env python3
"""Holds each area of the repository to a size a reviewer can read.

Each area has a target and a ceiling, in lines. The target is what
the area should be. The core's is set from what a reviewer is asked
to give: three days to read everything needed to judge the
proposal, the specification and the reference implementation, at
300 lines an hour of careful reading and five hours a day, 4,500
lines. That sits between what Bitcoin Core has merged for a script
language (Miniscript, about 3,100 lines) and what its reviewers
have called too much (a 41,000-line diff). The compiler's is two
sittings of 400 lines. The other targets are provisional. The
ceiling is where an area stands while it is brought down to its
target, and only ever moves down.

Every tracked file counts except vendored third-party material and
vector data: a file matching no named area lands in the last one,
so a new directory or file type cannot slip past. An area over its
ceiling fails, so nothing grows unnoticed. An area SLACK lines or
more under its ceiling fails too, so a change that shrinks an area
lowers the ceiling and the saving cannot be spent later.

Run with --report to print the table, the form a pull request
description quotes.
"""

import os
import subprocess
import sys

SLACK = 100

# (area, git pathspecs, target, ceiling). The core is everything a
# reader must hold to judge the proposal. The compiler is counted
# again inside the authoring tools, with its own limits.
BUDGETS = (
    ("core: spec and reference", ("spec/*.md", "python/bitlisp/*.py"), 4500, 6150),
    ("authoring tools", ("python/bitlisp_tools/*.py",), 3000, 3600),
    ("the compiler alone", ("python/bitlisp_tools/compiler.py",), 800, 1300),
    ("puzzles", ("puzzles/*",), 700, 700),
    ("tests", ("python/tests/*.py",), 6500, 10400),
    ("harnesses", ("tools/*.py", "ci/lint/*.py"), 1500, 3050),
    ("documents", ("*.md", ":!spec/*"), 5000, 6750),
)
EVERYTHING_ELSE = ("everything else", 400, 400)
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
    for area, pathspecs, target, ceiling in BUDGETS:
        names = tracked(root, pathspecs) - uncounted
        rest -= names
        rows.append((area, lines(root, names), target, ceiling))
    area, target, ceiling = EVERYTHING_ELSE
    rows.append((area, lines(root, rest), target, ceiling))

    report = "--report" in sys.argv[1:]
    failed = False
    for area, count, target, ceiling in rows:
        if count > ceiling:
            verdict = f"over its ceiling of {ceiling}: shrink it"
        elif ceiling - count >= SLACK:
            verdict = f"{ceiling - count} under its ceiling of {ceiling}: lower it"
        else:
            verdict = ""
        failed = failed or bool(verdict)
        if report or verdict:
            to_go = f"{count - target} to go" if count > target else "met"
            line = f"{area:<26}{count:>6}  target {target:>5}  {to_go:<11}"
            print(f"{line}{verdict}".rstrip())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
