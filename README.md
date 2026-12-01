# BitLisp

An executable specification for a Bitcoin Script successor: a CLVM-derived
predicate VM plus a condition vocabulary and validation layer,
committed under a new taproot leaf version.

Status: the VM, the condition vocabulary, the validation rules, and
the commitment scheme are specified and implemented, pinned by the
vector corpus, with the VM diffed against two oracle
implementations. Cost constants are provisional. Nothing here is
consensus-ready. The phased plan is in
[docs/execution-plan.md](docs/execution-plan.md).

## Reading the project

Judging the proposal takes two directories, about 4,950 lines.
Each specification document has the modules that implement it
beside it, and they are meant to be read together, in this order:

| specification | lines | implemented by | lines |
| --- | --- | --- | --- |
| `spec/SPEC.md`, how a program is committed and spent | 259 | `commitment.py`, `spend.py` | 342 |
| `spec/VM.md`, the evaluator and its operators | 264 | `machine.py`, `operators.py`, `serialize.py`, `sexp.py`, `secp256k1.py` | 1,115 |
| `spec/CONDITIONS.md`, what a program may demand of its transaction | 390 | `conditions.py` | 911 |
| `spec/VALIDATION.md`, how those demands are checked | 554 | `validation.py`, `tx.py` | 626 |
| `spec/COSTS.md`, the cost model | 228 | `costs.py` | 104 |

The modules are in `python/bitlisp/`, with `errors.py` and the
package's exports making up the rest.

Everything else is evidence or tooling, there to be run more than
read:

| path | lines | role |
| --- | --- | --- |
| `vectors/` | data | the test vector corpus, the source of truth for behavior, its case shapes in [vectors/README.md](vectors/README.md) |
| `python/tests/` | 10,300 | unit tests and property-based invariants |
| `tools/` | 2,900 | the vector runner, the differential harnesses against the oracles, the mutation harness. The vendored Bitcoin Core test framework under `tools/oracle/` is not counted |
| `python/bitlisp_tools/` | 3,850 | authoring tools: the compiler, the REPL and debugger, the single-spend runner. Not consensus |
| `puzzles/` | 600 | benchmark programs written in the authoring language |
| `docs/` | 6,200 | the reasons: decision records, the evaluation, the plan. [docs/README.md](docs/README.md) indexes them |

Every area has a target size. The core's is 4,500 lines, three
days of careful reading, and it is still above that. `ci/lint/size_budget.py`
holds each area to a ceiling that only moves down until the target
is met, and `python3 ci/lint/size_budget.py --report` prints where
each stands.

## Running the suite

```
python3 -m venv .venv
.venv/bin/pip install -e ".[dev,oracles]"
.venv/bin/pytest python/tests
.venv/bin/python tools/run_vectors.py
ci/lint/lint.sh
```

## Using the tools

The editable install adds eight console scripts:

```
.venv/bin/bitlisp [tx.json]                            # REPL with stepping debugger
.venv/bin/bitlisp-run <program> [solution] <tx.json>   # single-spend runner
.venv/bin/bitlisp-asm [text]                           # text to serialized bytecode hex
.venv/bin/bitlisp-disasm [hex]                         # serialized bytecode hex to text
.venv/bin/bitlisp-compile [source]                     # v0 language source to bytecode hex
.venv/bin/bitlisp-curry [hex] --arg <value>            # fix values into a program
.venv/bin/bitlisp-uncurry [hex]                        # split a curried program back out
.venv/bin/bitlisp-commit [program] [--sibling <hex>]   # leaf, root, control block, scriptPubKey
```

`bitlisp-run` reports the verdict, the emitted conditions, and the
cost for one spend, exiting 0 on a valid spend, 1 on an invalid
one, and 2 on input that could not be used. Under `--control-block`
it runs the spend as a witness, checking the program against the
spent scriptPubKey as a validator would. `bitlisp-commit` prints
what an output committing to a program commits to, and the control
block a spend of it carries. The converters read
stdin when no argument is given and compose in pipes. The REPL
loads the same transaction context, keeps a constants scratch
space, and drives the debugger with `step`, `next`, `cont`, and
`trace`. The REPL also accepts the language's definition forms
directly, so the language reference's examples paste as written.
The text syntax is specified in
[docs/lang/syntax.md](docs/lang/syntax.md) and the authoring
language in [docs/lang/language.md](docs/lang/language.md).

Working rules for agent sessions are in [CLAUDE.md](CLAUDE.md).

## License

MIT, matching Bitcoin Core and the wider Bitcoin ecosystem. Vendored
third-party material under `vectors/upstream/` and
`tools/oracle/bitcoincore/` stays under its upstream licenses, with
each license text carried beside the vendored files.
