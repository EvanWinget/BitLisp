"""One serialized program through each implementation.

Every runner returns the same shape, so outcomes compare with ==:
("ok", cost, result hex) on success and ("err", reason) on failure.
bitlisp's reason is its error code. The two pinned CLVM oracles give
their own message, which each harness maps to a code with its own
table.
"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))

import chia_rs  # noqa: E402
from bitlisp import BitLispError, run_serialized  # noqa: E402
from clvm import SExp  # noqa: E402
from clvm import run_program as clvm_run_program  # noqa: E402
from clvm.operators import OPERATOR_LOOKUP  # noqa: E402
from clvm.serialize import sexp_from_stream, sexp_to_stream  # noqa: E402

MAX_COST = 11_000_000_000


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
