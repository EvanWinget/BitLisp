"""The shared core of the differential harnesses.

One serialized program through each implementation, in one outcome
shape so results compare with ==: ("ok", cost, result hex) on success
and ("err", reason) on failure. bitlisp's reason is its error code.
The two pinned CLVM oracles give their own message, which classify
maps to a code through a harness's table.
"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))

import chia_rs  # noqa: E402
from bitlisp import NIL, BitLispError, run_serialized  # noqa: E402
from clvm import SExp  # noqa: E402
from clvm import run_program as clvm_run_program  # noqa: E402
from clvm.operators import OPERATOR_LOOKUP  # noqa: E402
from clvm.serialize import sexp_from_stream, sexp_to_stream  # noqa: E402

MAX_COST = 11_000_000_000

# chia_rs error message fragments mapped to bitlisp error codes.
RS_ERRORS = {
    "path into atom": "path_into_atom",
    "Division by zero": "div_by_zero",
    "takes exactly": "wrong_arg_count",
    "Requires Int Argument": "arg_not_atom",
    "= used on list": "arg_not_atom",
    "first of non-cons": "arg_not_pair",
    "rest of non-cons": "arg_not_pair",
    "Invalid Nil Terminator": "bad_arg_list",
    "clvm raise": "user_raise",
    "cost exceeded": "cost_exceeded",
    "Reserved operator": "reserved_operator",
    "bad encoding": "bad_encoding",
    ">s used on list": "arg_not_atom",
    "strlen requires an atom": "arg_not_atom",
    "substr requires an atom": "arg_not_atom",
    "concat on list": "arg_not_atom",
    "requires int32 args": "bad_index",
    "Invalid Indices": "index_out_of_range",
    "Shift too large": "shift_too_large",
    "lsh used on list": "arg_not_atom",
    "sha256 used on list": "arg_not_atom",
    "takes no more than": "wrong_arg_count",
    # Bare InvalidOperatorArg (no more specific fragment above) is the
    # consensus operand size limit. Keep it last: fragment matching is
    # first-hit in insertion order.
    "InvalidOperatorArg": "arg_too_long",
}


def q(node):
    """(q . node), the program that evaluates to node."""
    return (b"\x01", node)


def lst(*items):
    """The proper list of the items."""
    node = NIL
    for item in reversed(items):
        node = (item, node)
    return node


def classify(outcome, table):
    """An oracle outcome with its error message replaced by the
    bitlisp error code of the first table fragment it contains."""
    if outcome[0] == "ok":
        return outcome
    for fragment, code in table.items():
        if fragment in outcome[1]:
            return ("err", code)
    return ("err", f"UNMAPPED({outcome[1]})")


def run_bitlisp(program, env, max_cost):
    try:
        cost, result = run_serialized(program, env, max_cost)
    except BitLispError as exc:
        return ("err", exc.code)
    return ("ok", cost, result.hex())


def _oracle_hex(node):
    """An oracle's result tree, serialized by the Python oracle's own
    serializer so bitlisp's never vouches for itself."""
    buf = io.BytesIO()
    sexp_to_stream(SExp.to(node), buf)
    return buf.getvalue().hex()


def run_rs(program, env, max_cost, flags=0):
    """chia_rs, which is the consensus oracle at flags 0."""
    try:
        cost, node = chia_rs.run_chia_program(program, env, max_cost, flags)
    except Exception as exc:  # chia_rs raises ValueError
        return ("err", str(exc))
    return ("ok", cost, _oracle_hex(node))


def run_py(program, env, max_cost):
    """The Python clvm package, the secondary oracle."""
    try:
        cost, result = clvm_run_program(
            sexp_from_stream(io.BytesIO(program), SExp.to),
            sexp_from_stream(io.BytesIO(env), SExp.to),
            OPERATOR_LOOKUP,
            max_cost=max_cost,
        )
    except Exception as exc:
        return ("err", str(exc))
    return ("ok", cost, _oracle_hex(result))
