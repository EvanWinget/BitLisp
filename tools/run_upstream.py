#!/usr/bin/env python3
"""Runner for the vendored Chia CLVM command tests.

Each case under vectors/upstream/clvm/ is one brun command line and
the stdout the Python clvm package gave it. This runner never
compares stdout text. It reads the program, the environment, and the
expected result as s-expressions, runs the program through bitlisp
and the consensus oracle (chia_rs, flags 0), and judges the case into
a bucket:

- match: bitlisp reproduces the file. A success equals the consensus
  oracle's, cost included, and the oracle reproduces the file, so an
  expectation that drifted from consensus cannot pass. A FAIL is the
  same error class.
- D1, D3, D4: bitlisp rejects by design. D1 is unknown_operator on a
  program naming point_add or pubkey_for_exp, D3 unknown_operator on
  any other program, D4 operator_not_atom for a pair in operator
  position. Where the file expects success, the consensus oracle
  must still reproduce it exactly.
- D6: negative division, which the Python package rejects as
  deprecated. bitlisp must succeed with the consensus oracle's exact
  outcome.
- py_limits: the Python package enforces no operand size limits. A
  success expectation that bursts one must be arg_too_long in bitlisp
  and the operand size error in the consensus oracle.
- reader: the expected FAIL is the upstream assembler's own. The
  reader here must reject the program too.

A case that fits no bucket is a finding and fails the run.

Usage:
    python3 tools/run_upstream.py [--root vectors/upstream/clvm] [-v]
"""

import argparse
import shlex
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "python"))

from bitlisp import serialize  # noqa: E402
from bitlisp_tools import ParseError as ReaderError  # noqa: E402
from bitlisp_tools import assemble, definable  # noqa: E402
from bitlisp_tools.reader import tokenize  # noqa: E402
from diff_core import (  # noqa: E402
    MAX_COST,
    RS_ERRORS,
    classify,
    run_bitlisp,
    run_rs,
)

# The CLVM operators BitLisp has no name for. They read as their CLVM
# opcodes, atoms BitLisp's evaluator rejects, so the divergence cases
# reach the evaluator instead of failing in the reader.
CLVM_ONLY = {"point_add": b"\x1d", "pubkey_for_exp": b"\x1e", "softfork": b"\x24"}

# FAIL-message fragments, first match wins. Each maps to the bitlisp
# error class the case must reproduce, or to a bucket.
FAIL_RULES = (
    ("missing )", "reader"),
    ("illegal dot expression", "reader"),
    ("div operator with negative operands is deprecated", "D6"),
    ("point_add", "D1"),
    ("pubkey_for_exp", "D1"),
    ("softfork", "D3"),
    ("cost must be > 0", "D3"),
    ("unknown op ", "D3"),
    ("in ((", "D4"),
    ("unimplemented operator", "unknown_operator"),
    ("invalid operator", "unknown_operator"),
    ("path into atom", "path_into_atom"),
    ("first of non-cons", "arg_not_pair"),
    ("rest of non-cons", "arg_not_pair"),
    ("apply requires exactly 2 parameters", "wrong_arg_count"),
    ("takes exactly", "wrong_arg_count"),
    ("takes at least", "wrong_arg_count"),
    ("takes no more than", "wrong_arg_count"),
    ("requires int32 args", "bad_index"),
    ("requires int args", "arg_not_atom"),
    (" on list", "arg_not_atom"),
    ("invalid indices", "index_out_of_range"),
    ("shift too large", "shift_too_large"),
    ("div with 0", "div_by_zero"),
    ("divmod with 0", "div_by_zero"),
    ("clvm raise", "user_raise"),
    ("cost exceeded", "cost_exceeded"),
)

# brun flags that change nothing a case means: -n is how the result
# is printed, and --strict which FAIL spelling an unknown operator
# gets, an operator bitlisp rejects either way. A --backend flag,
# ignored the same way, names the upstream implementation that ran.
NO_OP_FLAGS = ("-n", "--no-keywords", "--strict")

BUCKETS = ("match", "D1", "D3", "D4", "D6", "py_limits", "reader", "findings")


class CaseError(Exception):
    """A file this runner cannot interpret, or a case that fits no
    bucket. Always a finding."""


def read_text(text):
    """The node for one s-expression in the upstream assembler's
    syntax: BitLisp's own reader, with every symbol it would reject
    bound the way upstream reads it, a CLVM-only operator as its
    opcode and any other name, foo-bar say, as the bytes of the name.
    Text the two syntaxes read differently reads as BitLisp: a ;
    comment, BitLisp's own operator names secp_verify and
    sha256tree, 0X hex, a quote inside a bare token, whitespace
    other than space, tab, and the line ends, and digits outside
    ASCII. No vendored case holds any of these."""
    symbols = {token: token.encode() for token, _ in tokenize(text) if definable(token)}
    return assemble(text, symbols | CLVM_ONLY)


class Case:
    """One vendored file: leading # comments, a brun command line,
    then the stdout it is expected to print."""

    def __init__(self, path):
        lines = path.read_text().splitlines()
        while lines and lines[0].startswith("#"):
            lines.pop(0)
        if not lines:
            raise CaseError("no command line")
        self.command = lines.pop(0)
        self._parse_command(shlex.split(self.command))
        self._parse_expected(lines)

    def _parse_command(self, args):
        if args[:1] != ["brun"]:
            raise CaseError(f"not a brun command: {self.command}")
        self.show_cost = self.dump = self.verbose = False
        self.max_cost = None
        positional = []
        args = iter(args[1:])
        for arg in args:
            if arg in ("-c", "--cost"):
                self.show_cost = True  # a cost line precedes the result
            elif arg in ("-d", "--dump"):
                self.dump = True  # the result is printed as serialized hex
            elif arg in ("-v", "--verbose"):
                self.verbose = True  # an evaluation trace follows the result
            elif arg in ("-m", "--max-cost"):
                try:
                    self.max_cost = int(next(args))
                except StopIteration, ValueError:
                    raise CaseError(f"bad max cost: {self.command}") from None
                if self.max_cost <= 0:
                    raise CaseError(f"non-positive max cost: {self.command}")
            elif arg in NO_OP_FLAGS or arg.startswith("--backend"):
                pass
            elif arg.startswith("-") and not arg[1:].isdigit():
                raise CaseError(f"unrecognized flag {arg}: {self.command}")
            else:
                positional.append(arg)
        if not 1 <= len(positional) <= 2:
            raise CaseError(f"expected program [env]: {self.command}")
        self.program_text, self.env_text = (*positional, "()")[:2]

    def _parse_expected(self, lines):
        if not lines:
            raise CaseError("no expected output")
        self.expected_cost = None
        if lines[0].startswith("FAIL: "):
            message = lines.pop(0)[len("FAIL: ") :]
            kinds = [kind for fragment, kind in FAIL_RULES if fragment in message]
            if not kinds:
                raise CaseError(f"unmapped FAIL message: {message}")
            self.expected = ("err", kinds[0])
        else:
            if self.show_cost:
                if not lines[0].startswith("cost = "):
                    raise CaseError("missing cost line")
                self.expected_cost = int(lines.pop(0)[len("cost = ") :])
            if not lines:
                raise CaseError("missing result line")
            self.expected = ("ok", lines.pop(0))
        if any(line.strip() for line in lines) and not self.verbose:
            raise CaseError("unexpected trailing output")


def expected_hex(case):
    """The expected result of a success case, serialized, as hex."""
    text = case.expected[1]
    if not case.dump:
        return serialize(read_text(text)).hex()
    try:
        return bytes.fromhex(text).hex()
    except ValueError:
        raise CaseError(f"bad dump hex: {text!r}") from None


def judge(case):
    """Returns the case's bucket, or raises CaseError with the finding."""
    status, expected = case.expected
    wants_reader = case.expected == ("err", "reader")
    try:
        program = serialize(read_text(case.program_text))
    except ReaderError as exc:
        if wants_reader:
            return "reader"
        raise CaseError(f"reader rejected the program: {exc}") from None
    if wants_reader:
        raise CaseError("upstream's reader rejected this, ours parsed it")
    env = serialize(read_text(case.env_text))
    budget = case.max_cost or MAX_COST
    bl = run_bitlisp(program, env, budget)
    rs = run_rs(program, env, budget)

    by_design = None
    if bl == ("err", "unknown_operator"):
        bls = any(name in case.command for name in ("point_add", "pubkey_for_exp"))
        by_design = "D1" if bls else "D3"
    elif bl == ("err", "operator_not_atom"):
        by_design = "D4"

    if status == "ok":
        if bl == ("err", "arg_too_long"):
            # The file predates the consensus operand limits, which
            # the Python package never enforced.
            if classify(rs, RS_ERRORS) == bl:
                return "py_limits"
            raise CaseError(f"bitlisp gave {bl}, the consensus oracle {rs}")
        if (
            rs[0] != "ok"
            or rs[2] != expected_hex(case)
            or case.expected_cost not in (None, rs[1])
        ):
            raise CaseError(f"consensus oracle does not reproduce the file: {rs}")
        if bl == rs:
            return "match"
        if by_design is None:
            raise CaseError(f"bitlisp gave {bl}, the consensus oracle {rs}")
        return by_design
    if expected == "D6":
        if bl[0] != "ok" or bl != rs:
            raise CaseError(f"D6: bitlisp gave {bl}, the consensus oracle {rs}")
        return "D6"
    if expected in ("D1", "D3", "D4"):
        if by_design != expected:
            raise CaseError(f"expected {expected}, bitlisp gave {by_design or bl}")
        return by_design
    if bl != ("err", expected):
        raise CaseError(f"expected {expected}, bitlisp gave {bl}")
    return "match"


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", default="vectors/upstream/clvm")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    root = REPO_ROOT / args.root

    paths = sorted(root.rglob("*.txt"))
    if not paths:
        print(f"no cases under {root}", file=sys.stderr)
        return 1
    counts = Counter()
    for path in paths:
        name = path.relative_to(root).as_posix()
        try:
            bucket = judge(Case(path))
        except (CaseError, ReaderError) as exc:
            bucket = "findings"
            print(f"FINDING {name}: {exc}", file=sys.stderr)
        counts[bucket] += 1
        if args.verbose and bucket not in ("match", "findings"):
            print(f"{bucket}: {name}")
    summary = ", ".join(f"{counts[bucket]} {bucket}" for bucket in BUCKETS)
    print(f"{len(paths)} cases: {summary}")
    return 1 if counts["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
