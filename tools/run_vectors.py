#!/usr/bin/env python3
"""BitLisp vector corpus runner.

Discovers every vector file under vectors/ (excluding vectors/upstream/,
which holds vendored third-party data in its original format), validates
the envelope, and dispatches each suite to its runner.

Envelope format (v0), one JSON object per file:

    {
        "schema": "bitlisp-vector-v0",
        "suite": "vm" | "conditions" | "spend" | "validation",
        "spec": "<citation of the spec section the cases pin>",
        "cases": [ ... ]
    }

Case shapes are suite-specific, each runner below documents its own.
Envelope and cases are closed shapes: an unknown key is rejected,
because it is more likely a typo'd field than an extension, and a
typo'd max_cost would otherwise rerun its case at the default budget
and pass while pinning nothing.

Exit status: 0 when every case in every suite passes, 1 otherwise.
"""

import json
import sys
import traceback
from dataclasses import fields
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VECTOR_ROOT = REPO_ROOT / "vectors"
sys.path.insert(0, str(REPO_ROOT / "python"))

from bitlisp import (  # noqa: E402
    BaseConsensusError,
    BitLispError,
    TxInput,
    deserialize,
    evaluate_spend,
    parse_conditions,
    run_serialized,
    serialize,
    validate_transaction,
)
from bitlisp.conditions import Reserved, Specifier  # noqa: E402
from bitlisp.errors import CODES  # noqa: E402

SCHEMA = "bitlisp-vector-v0"
SUITES = ("vm", "conditions", "spend", "validation")


class VectorError(Exception):
    """A vector file is malformed or a case failed."""


class MalformedCase(VectorError):
    """A case raised outside the error taxonomy: a malformed vector,
    or an implementation raising something no vector can expect.
    Distinct so tooling that judges implementations by vector verdict
    (the mutation harness) can tell the two apart. A suite raises it
    only after every other case in the file has run, so a case that
    reaches a verdict is never hidden behind one that escaped."""


def check_keys(obj, required, optional=frozenset(), where=""):
    if missing := required - set(obj):
        raise VectorError(f"{where}missing keys {sorted(missing)}")
    if extra := set(obj) - required - optional:
        raise VectorError(f"{where}unknown keys {sorted(extra)}")


def validate_envelope(obj, path="<memory>"):
    """Checks the envelope shape. Returns the validated object."""
    if not isinstance(obj, dict):
        raise VectorError(f"{path}: envelope must be a JSON object")
    check_keys(obj, {"schema", "suite", "spec", "cases"}, where=f"{path}: ")
    if obj["schema"] != SCHEMA:
        raise VectorError(f"{path}: schema must be {SCHEMA!r}, got {obj['schema']!r}")
    if obj["suite"] not in SUITES:
        raise VectorError(
            f"{path}: suite must be one of {SUITES}, got {obj['suite']!r}"
        )
    if not isinstance(obj["spec"], str) or not obj["spec"]:
        raise VectorError(f"{path}: spec citation must be a non-empty string")
    if not isinstance(obj["cases"], list):
        raise VectorError(f"{path}: cases must be a list")
    return obj


def discover(root=VECTOR_ROOT):
    """Yields vector file paths in sorted order, skipping upstream/."""
    for path in sorted(root.rglob("*.json")):
        if "upstream" in path.relative_to(root).parts:
            continue
        yield path


def expect_of(case, shapes, wording):
    """The case's expect object, which must carry exactly one of the
    key sets in shapes."""
    expect = case["expect"]
    if not isinstance(expect, dict) or set(expect) not in shapes:
        raise VectorError(f"expect must be exactly {wording}")
    return expect


def check_error_code(expect):
    if "error" in expect and expect["error"] not in CODES:
        raise VectorError(f"unknown expected error code {expect['error']!r}")


def check_outcome(expect, outcome):
    if outcome != expect:
        raise VectorError(f"expected {expect}, got {outcome}")


def run_vm_case(case):
    """One vm case: serialized program and env, both hex, run under
    max_cost, 11,000,000,000 when the case names none. expect is
    {result, cost} with the result as hex, or {error}."""
    check_keys(case, {"name", "program", "env", "expect"}, {"max_cost"})
    got = case["expect"]
    got = sorted(got) if isinstance(got, dict) else repr(got)
    expect = expect_of(
        case,
        ({"result", "cost"}, {"error"}),
        f"{{result, cost}} or {{error}}, got {got}",
    )
    program = bytes.fromhex(case["program"])
    env = bytes.fromhex(case["env"])
    max_cost = case.get("max_cost", 11_000_000_000)
    try:
        cost, result = run_serialized(program, env, max_cost)
        outcome = {"result": result.hex(), "cost": cost}
    except BitLispError as exc:
        outcome = {"error": exc.code}
    check_error_code(expect)
    check_outcome(expect, outcome)


def _json_value(value):
    """The pinned JSON form of one parsed operand: integers as
    integers, bytes as hex, a participant specifier as its
    commitment value and its fields in operand order."""
    if isinstance(value, bool) or not isinstance(value, int | bytes | Specifier):
        raise VectorError(f"no JSON form for operand {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, bytes):
        return value.hex()
    return {
        "commitment": value.commitment,
        "fields": [_json_value(field) for field in value.fields],
    }


def _condition_json(cond):
    """The pinned JSON form of one parsed condition: its opcode, then
    every operand under its model field name, derived fields such as
    CREATE_OUTPUT_TAPROOT's script_pubkey included. A reserved
    condition pins its cost and its raw argument nodes as serialized
    hex."""
    if isinstance(cond, Reserved):
        return {
            "opcode": cond.opcode,
            "cost": cond.cost,
            "args": [serialize(arg).hex() for arg in cond.args],
        }
    return {
        "opcode": cond.opcode,
        **{
            field.name: _json_value(getattr(cond, field.name))
            for field in fields(cond)
            if field.name != "opcode"
        },
    }


def run_conditions_case(case):
    """One conditions case: the strict canonical serialization of a
    condition-list node, as hex, parsed under max_cost. expect is
    {parsed} with one condition JSON object per condition, {parsed,
    cost}, or {error}.

    max_cost is the inclusive per-input budget of the parse, unlimited
    when absent, with the accrued total starting at zero: these cases
    pin the condition layer's own charges in isolation. Cases that
    pin costs state the expected total in expect.cost.
    """
    check_keys(case, {"name", "conditions", "expect"}, {"max_cost"})
    expect = expect_of(
        case,
        ({"parsed"}, {"parsed", "cost"}, {"error"}),
        "{parsed}, {parsed, cost}, or {error}",
    )
    check_error_code(expect)
    try:
        node = deserialize(bytes.fromhex(case["conditions"]))
    except BitLispError as exc:
        raise VectorError(f"conditions field does not deserialize: {exc}") from None
    try:
        cost, parsed = parse_conditions(node, case.get("max_cost"))
        outcome = {"parsed": [_condition_json(c) for c in parsed]}
        if "cost" in expect:
            outcome["cost"] = cost
    except BitLispError as exc:
        outcome = {"error": exc.code}
    check_outcome(expect, outcome)


def run_spend_case(case):
    """One spend case: one input's witness through the per-input
    stages, from witness shape to the parsed condition list.

    script_pubkey is the spent taproot scriptPubKey. witness is the
    input's elements as the transaction serializes them, the control
    block last, an annex after it when present. max_cost is required:
    the budget function is not fixed yet, so every case states the
    budget it runs under. A successful expect carries the conditions
    in the conditions suite's JSON form, the cost, and the execution
    identity read from the control block (tapleaf, merkle_root,
    internal_key), plus annex_hash, the sha_annex digest, exactly
    when the witness carries an annex.

    Every case is a spend base consensus accepts: a witness base
    consensus would reject, or one that is not a BitLisp spend, has
    no outcome under this layer and is a malformed vector.
    """
    check_keys(case, {"name", "script_pubkey", "witness", "max_cost", "expect"})
    success_keys = {"conditions", "tapleaf", "merkle_root", "internal_key", "cost"}
    expect = expect_of(
        case,
        (success_keys, success_keys | {"annex_hash"}, {"error"}),
        "{conditions, tapleaf, merkle_root, internal_key, cost}, "
        "those plus annex_hash, or {error}",
    )
    check_error_code(expect)
    if not isinstance(case["witness"], list):
        raise VectorError("witness must be a list of hex elements")
    # The outpoint, amount, and sequence are filler: nothing before
    # the transaction stage reads them.
    tx_input = TxInput(
        txid=b"\x00" * 32,
        index=0,
        script_pubkey=bytes.fromhex(case["script_pubkey"]),
        amount=1,
        sequence=0xFFFFFFFF,
    )
    witness = [bytes.fromhex(element) for element in case["witness"]]
    try:
        cost, spent = evaluate_spend(tx_input, witness, case["max_cost"])
        outcome = {
            "conditions": [_condition_json(c) for c in spent.conditions],
            "tapleaf": spent.tapleaf.hex(),
            "merkle_root": spent.merkle_root.hex(),
            "internal_key": spent.internal_key.hex(),
            "cost": cost,
        }
        if spent.annex_hash is not None:
            outcome["annex_hash"] = spent.annex_hash.hex()
    except BaseConsensusError as exc:
        raise VectorError(f"outside BitLisp, base consensus decides: {exc}") from None
    except BitLispError as exc:
        outcome = {"error": exc.code}
    check_outcome(expect, outcome)


def run_validation_case(case):
    """One validation case: a transaction whose BitLisp inputs carry
    the condition lists their programs produced, validated whole.
    expect is {"valid": true} or {error}.

    The tx object is the single-spend runner's transaction context,
    built by its load_context, one statement of the shape for both
    consumers. A ContextError from it marks a malformed tx object,
    while a BitLispError from a carried condition list is a case
    outcome.
    """
    # Imported here and not at the top: the authoring tools sit above
    # the reference, and a defect that stops them importing must not
    # stop the other three suites from judging the reference.
    from bitlisp_tools.runner import ContextError, load_context

    check_keys(case, {"name", "tx", "expect"})
    expect = expect_of(case, ({"valid"}, {"error"}), "{valid} or {error}")
    if "valid" in expect and expect["valid"] is not True:
        raise VectorError("expect.valid must be true, invalidity pins an error code")
    check_error_code(expect)
    try:
        tx = load_context(case["tx"])
        validate_transaction(tx)
        outcome = {"valid": True}
    except ContextError as exc:
        raise VectorError(str(exc)) from None
    except BitLispError as exc:
        outcome = {"error": exc.code}
    check_outcome(expect, outcome)


def _make_suite_runner(case_runner):
    def run_suite(envelope, path):
        names = set()
        escaped = None
        for index, case in enumerate(envelope["cases"]):
            name = case.get("name", f"case {index}")
            if name in names:
                raise VectorError(f"{path}: duplicate case name {name!r}")
            names.add(name)
            try:
                case_runner(case)
            except VectorError as exc:
                raise VectorError(f"{path}: {name}: {exc}") from None
            except Exception as exc:
                # The remaining cases still run: a verdict on any of
                # them outranks an exception that escaped this one.
                if escaped is None:
                    escaped = (name, exc)
        if escaped is not None:
            name, exc = escaped
            raise MalformedCase(f"{path}: {name}: malformed case: {exc!r}") from exc

    return run_suite


RUNNERS = {
    "vm": _make_suite_runner(run_vm_case),
    "conditions": _make_suite_runner(run_conditions_case),
    "spend": _make_suite_runner(run_spend_case),
    "validation": _make_suite_runner(run_validation_case),
}


def run_file(path):
    """Runs one vector file. Returns the number of cases executed."""
    with open(path, encoding="utf-8") as fh:
        try:
            obj = json.load(fh)
        except json.JSONDecodeError as exc:
            raise VectorError(f"{path}: invalid JSON: {exc}") from exc
    envelope = validate_envelope(obj, path=str(path))
    RUNNERS[envelope["suite"]](envelope, path)
    return len(envelope["cases"])


def main():
    files = list(discover())
    total_cases = 0
    failures = 0
    for path in files:
        try:
            total_cases += run_file(path)
        except VectorError as exc:
            print(f"FAIL {exc}", file=sys.stderr)
            if isinstance(exc, MalformedCase):
                traceback.print_exception(exc.__cause__, file=sys.stderr)
            failures += 1
    print(
        f"run_vectors: {len(files)} file(s), {total_cases} case(s), "
        f"{failures} failure(s)"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
