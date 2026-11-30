"""Single-spend execution over the consensus package.

Loads a transaction context shaped like a validation vector's tx
object, runs one input's program and solution through evaluation,
condition parsing, and full validation, and renders the parsed
conditions for display. A spend runs in one of two forms. The view
form takes the input's execution identity as the context states it,
the quick loop for a program not yet committed anywhere. The
witness form takes a control block, assembles the witness a spend
of the program carries, and runs every stage a validator runs, the
leaf and scriptPubKey checks included. Consensus behavior all lives
in the bitlisp package. This module only sequences it and formats
its results.
"""

from dataclasses import fields, replace

import bitlisp.conditions
from bitlisp import (
    BitLispError,
    Transaction,
    TxInput,
    TxOutput,
    deserialize,
    parse_conditions,
    run,
    serialize,
    validate_transaction,
)
from bitlisp.commitment import ANNEX_TAG, compact_size, tree_hash
from bitlisp.conditions import SPECIFIER_OPERANDS, Reserved, Specifier
from bitlisp.errors import BaseConsensusError
from bitlisp.spend import evaluate_spend

from .compiler import CONDITION_NAMES
from .printer import disassemble

# The inclusive budget applied when the caller names none, the same
# default the vector corpus runs under.
DEFAULT_MAX_COST = 11_000_000_000


class ContextError(Exception):
    """A transaction context the runner cannot use: a shape defect in
    the tx object, or a spend selection it cannot support. Never a
    spend verdict, which is BitLispError's job."""


# The key sets of a tx object, each input in it, and each output.
_TX_KEYS = {"version", "locktime", "inputs", "outputs"}
_INPUT_KEYS = {"txid", "index", "script_pubkey", "amount"}
_INPUT_OPTIONAL_KEYS = {
    "sequence",
    "conditions",
    "script_sig",
    "tapleaf",
    "merkle_root",
    "internal_key",
    "annex_hash",
}
_OUTPUT_KEYS = {"script_pubkey", "amount"}


def _check_keys(obj, what, each, required, optional=frozenset()):
    """Raises unless obj is a JSON object holding every required key
    and none beyond the optional ones. A key defect names the object
    as what, and a value that is no object at all names it as each."""
    if not isinstance(obj, dict):
        raise ContextError(f"{each} must be a JSON object")
    if missing := required - set(obj):
        raise ContextError(f"{what} missing keys {sorted(missing)}")
    if extra := set(obj) - required - optional:
        raise ContextError(f"{what} unknown keys {sorted(extra)}")


def _optional_hex(entry, key):
    return bytes.fromhex(entry[key]) if key in entry else None


def _int_field(value, what):
    # bool is an int subclass, so a JSON true would otherwise pass
    # as 1 through every integer range check downstream.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContextError(f"{what} must be an integer")
    return value


def _carried_conditions(entry):
    """The parsed condition list an input entry carries, or None."""
    if "conditions" not in entry:
        return None
    try:
        node = deserialize(bytes.fromhex(entry["conditions"]))
    except (BitLispError, TypeError, ValueError) as exc:
        raise ContextError(f"conditions field does not deserialize: {exc}") from None
    # Carried lists parse unbudgeted: their evaluations happened
    # elsewhere, each under its own budget.
    return parse_conditions(node, None)[1]


def load_context(obj):
    """Builds the transaction model from a corpus-shaped tx object.

    The shape is the validation corpus's, closed at every level: the
    key sets above, exactly. Byte fields are plain hex strings. The
    transaction model requires the execution-identity triple on
    every condition-carrying input, and the runner's target input
    needs it too, since conditions are installed there after
    evaluation. annex_hash is the sha_annex digest of an annex the
    input's witness carries, absent when it carries none.

    A carried conditions field is an already-evaluated serialized
    condition list. One that does not deserialize is a shape defect,
    because evaluation only ever materializes well-formed nodes. One
    that deserializes but does not parse describes an invalid spend,
    so that BitLispError propagates. Every other defect, including
    ValueError from the model constructors, raises ContextError.
    """
    _check_keys(obj, "tx", "tx context", _TX_KEYS)
    if not isinstance(obj["inputs"], list) or not isinstance(obj["outputs"], list):
        raise ContextError("tx inputs and outputs must be arrays")
    carried = []
    for entry in obj["inputs"]:
        _check_keys(entry, "input", "each input", _INPUT_KEYS, _INPUT_OPTIONAL_KEYS)
        carried.append(_carried_conditions(entry))
    for entry in obj["outputs"]:
        _check_keys(entry, "output", "each output", _OUTPUT_KEYS)
    try:
        return Transaction(
            version=_int_field(obj["version"], "version"),
            locktime=_int_field(obj["locktime"], "locktime"),
            inputs=tuple(
                TxInput(
                    txid=bytes.fromhex(entry["txid"]),
                    index=_int_field(entry["index"], "input index"),
                    script_pubkey=bytes.fromhex(entry["script_pubkey"]),
                    amount=_int_field(entry["amount"], "input amount"),
                    sequence=_int_field(entry.get("sequence", 0xFFFFFFFF), "sequence"),
                    conditions=conditions,
                    script_sig=bytes.fromhex(entry.get("script_sig", "")),
                    tapleaf=_optional_hex(entry, "tapleaf"),
                    merkle_root=_optional_hex(entry, "merkle_root"),
                    internal_key=_optional_hex(entry, "internal_key"),
                    annex_hash=_optional_hex(entry, "annex_hash"),
                )
                for entry, conditions in zip(obj["inputs"], carried, strict=True)
            ),
            outputs=tuple(
                TxOutput(
                    bytes.fromhex(entry["script_pubkey"]),
                    _int_field(entry["amount"], "output amount"),
                )
                for entry in obj["outputs"]
            ),
        )
    except (TypeError, ValueError) as exc:
        raise ContextError(f"tx violates the model's base rules: {exc}") from None


def spend_witness(program, solution, control_block, annex=None):
    """The witness elements a spend of program over solution carries,
    in the order the transaction serializes them: the solution, the
    program, the leaf script (the program's tree hash), the control
    block, and the annex after it when there is one."""
    elements = [
        serialize(solution),
        serialize(program),
        tree_hash(program),
        control_block,
    ]
    if annex is not None:
        elements.append(annex)
    return elements


def witness_size(witness):
    """The bytes a witness adds to its transaction: the element
    count, then each element behind its length, both as compact
    sizes. Each of these bytes weighs one weight unit, a quarter of a
    virtual byte."""
    return len(compact_size(len(witness))) + sum(
        len(compact_size(len(element))) + len(element) for element in witness
    )


def run_spend(
    program,
    solution,
    tx,
    input_index=0,
    max_cost=DEFAULT_MAX_COST,
    control_block=None,
    annex=None,
):
    """Runs one input's spend and validates the whole transaction.

    Without a control block this is the view form: evaluation, then
    condition parsing against the same inclusive budget, with the
    target input's execution identity taken as the context states
    it. With one it is the witness form: the witness of
    spend_witness goes through every per-input stage a validator
    runs, so the element bound, the leaf check, and the annex rule
    apply, and the identity is read from the control block after it
    is checked against the target's scriptPubKey. Either way every
    validation rule then runs with the parsed list installed on
    that input. Returns (cost, conditions) on success, with cost
    the budget's accrued total across evaluation and parsing.

    Raises BitLispError when the spend is invalid, and ContextError
    when the selection is unusable. That includes a witness-form
    spend base consensus would refuse before any BitLisp rule runs,
    which is a wrong context and not a verdict.
    """
    if not 0 <= input_index < len(tx.inputs):
        raise ContextError(
            f"input index {input_index} out of range for {len(tx.inputs)} input(s)"
        )
    target = tx.inputs[input_index]
    if target.conditions is not None:
        raise ContextError(f"input {input_index} already carries conditions")
    identity = (target.tapleaf, target.merkle_root, target.internal_key)
    if control_block is None:
        if annex is not None:
            raise ContextError("an annex needs a control block, the witness form")
        if None in identity:
            raise ContextError(
                f"input {input_index} must carry tapleaf, merkle_root, and "
                "internal_key, the executing input's identity, or the spend "
                "must name a control block"
            )
        vm_cost, result = run(program, solution, max_cost)
        cost, conditions = parse_conditions(result, max_cost, cost=vm_cost)
        spent = replace(target, conditions=conditions)
    else:
        if identity != (None, None, None) or target.annex_hash is not None:
            raise ContextError(
                f"input {input_index} states an identity or an annex hash, which "
                "a spend under a control block derives from its witness"
            )
        tag = bytes([ANNEX_TAG])
        if annex is not None and annex[:1] != tag:
            raise ContextError(f"an annex begins with the byte {ANNEX_TAG:#04x}")
        if control_block[:1] == tag:
            raise ContextError(
                f"a control block beginning {ANNEX_TAG:#04x} reads as an annex"
            )
        if target.script_sig:
            raise ContextError(
                f"input {input_index} carries a scriptSig, which a taproot "
                "spend leaves empty"
            )
        witness = spend_witness(program, solution, control_block, annex)
        try:
            cost, spent = evaluate_spend(target, witness, max_cost)
        except BaseConsensusError as exc:
            raise ContextError(f"not a spend of input {input_index}: {exc}") from None
    inputs = list(tx.inputs)
    inputs[input_index] = spent
    validate_transaction(replace(tx, inputs=tuple(inputs)))
    return cost, spent.conditions


def report_spend(
    program,
    solution,
    tx,
    input_index=0,
    max_cost=DEFAULT_MAX_COST,
    control_block=None,
    annex=None,
):
    """Runs the spend as run_spend does and returns the display
    lines of a valid one: each condition, the witness's size when
    the spend ran in the witness form, and the verdict with the
    cost."""
    cost, conditions = run_spend(
        program, solution, tx, input_index, max_cost, control_block, annex
    )
    lines = [render_condition(condition) for condition in conditions]
    if control_block is not None:
        witness = spend_witness(program, solution, control_block, annex)
        lines.append(f"witness: {witness_size(witness)} bytes")
    lines.append(f"valid: {len(conditions)} condition(s), cost {cost} of {max_cost}")
    return lines


# A parsed condition displays under its vocabulary name, found by
# the opcode it carries.
_OPCODE_NAMES = {getattr(bitlisp.conditions, name): name for name in CONDITION_NAMES}


def _specifier_text(specifier):
    names = SPECIFIER_OPERANDS[specifier.commitment]
    parts = [f"commitment={specifier.commitment}"]
    parts += [
        f"{name}={_value_text(value)}"
        for name, value in zip(names, specifier.fields, strict=True)
    ]
    return "{" + " ".join(parts) + "}"


def _value_text(value):
    if isinstance(value, bool) or not isinstance(value, int | bytes | Specifier):
        raise ValueError(f"no display form for {value!r}")
    if isinstance(value, int):
        return str(value)
    if isinstance(value, bytes):
        return "0x" + value.hex()
    return _specifier_text(value)


def render_condition(cond):
    """One display line for a parsed condition.

    The vocabulary name, then field=value operands in the parsed
    model's field order. Integer operands print decimal and byte
    operands print 0x hex, so every operand shows in the shape its
    schema declares and the reader never guesses a type from a byte
    length. Empty bytes print as 0x, and every operand spelling
    assembles back to the same atom.
    """
    if isinstance(cond, Reserved):
        args = " ".join(disassemble(arg) for arg in cond.args)
        return f"RESERVED_{cond.opcode:#04x} cost={cond.cost} args=[{args}]"
    # opcode is a dataclass field only on a signature assert, and
    # the name already spells it, so it never prints as an operand.
    operands = " ".join(
        f"{f.name}={_value_text(getattr(cond, f.name))}"
        for f in fields(cond)
        if f.name != "opcode"
    )
    return f"{_OPCODE_NAMES[cond.opcode]} {operands}"
