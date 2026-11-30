# BitLisp VM

Status: Phase 1 complete (2026-07-29). This document is normative for
the evaluator core and the complete v0 operator table. Constants
marked PROVISIONAL and the open questions in the VM record's design
decision record are owed to Phase 4.

The evaluator is CLVM-derived. The shared core must be bit-for-bit
equivalent to the pinned consensus oracle (`chia-rs`, flags 0) on the
operator intersection. Every deliberate difference carries a
divergence label (D1 to D9). The VM record in
[docs/vm-record.md](../docs/vm-record.md) holds the divergence table,
the oracle provenance, and the design decision record behind those
labels, and nothing in it is needed to predict a vector's outcome.
Every behavior in this document is pinned by vectors in
`vectors/vm/`.

## 1. Values

A value (node) is either an **atom** (a byte string, possibly empty) or
a **pair** of two values. There are no other types.

- **nil** is the empty atom. It serves as the empty list, boolean
  false, and the integer zero.
- **TRUE** as produced by predicate operators is the one-byte atom
  `0x01`. Any value other than nil is truthy.
- **Integers** are atoms read as signed big-endian two's complement.
  The empty atom is zero. Operators accept redundantly encoded integer
  arguments (leading `0x00` on non-negatives, leading `0xff` on
  negatives) and cost them at their actual byte length. Operator
  *results* are always minimally encoded: no redundant leading byte,
  zero is the empty atom.
- **Proper list**: nil, or a pair whose rest is a proper list.

## 2. Serialization

BitLisp uses the CLVM serialization format with strict canonicality
rules on input (divergence D5). One node serializes as follows.

| First byte | Meaning |
| --- | --- |
| `0x00`-`0x7f` | One-byte atom containing that byte |
| `0x80`-`0xbf` | Atom, length in the low 6 bits, bytes follow |
| `0xc0`-`0xdf` | Atom, 13-bit length: low 5 bits then 1 more length byte |
| `0xe0`-`0xef` | Atom, 20-bit length: low 4 bits then 2 more length bytes |
| `0xf0`-`0xf7` | Atom, 27-bit length: low 3 bits then 3 more length bytes |
| `0xf8`-`0xfb` | Atom, 34-bit length: low 2 bits then 4 more length bytes |
| `0xfc`, `0xfd` | Invalid |
| `0xfe` | Invalid (CLVM back-reference marker, not in BitLisp v0) |
| `0xff` | Pair: the two serialized children follow |

nil is `0x80` (the zero-length case of the second row).

Deserialization operates on an immutable byte string. The reference
implementation rejects any other input type with `bad_encoding`
before reading a byte, so type coercion can never produce a
differently shaped tree.

The deserializer rejects, with error `bad_encoding`:

1. Truncated input, and input with trailing bytes after the root node.
   Deserialization consumes the input exactly.
2. Non-minimal length encodings. An atom must use the shortest form
   that can express its length, and a one-byte atom with value
   `0x00`-`0x7f` must use the one-byte form.
3. The `0xfc`, `0xfd`, and `0xfe` prefixes.

The serializer emits the canonical form. Serialize and deserialize are
exact inverses on the accepted domain.

The length forms cap an atom at 2^34 - 1 bytes, so a longer atom has
no wire encoding. The serializer reports `bad_encoding` for such an
atom, the one case where that error arises outside deserialization.
Input atoms are never oversized, deserialization bounds them by
construction. Evaluation can only build an oversized atom as a
freshly allocated operator result, and every freshly built result
atom charges `MALLOC_COST_PER_BYTE = 10` per byte, so reaching this
rejection requires a budget of at least 10 * 2^34, about 1.7 * 10^11
cost units. The Phase 4 weight mapping is expected to grant budgets
far below that threshold, making the rejection unreachable in
consensus (a Phase 4 question, recorded in the VM record's D7 entry).

## 3. Evaluation

`run(program, env, max_cost)` returns `(cost, value)` or an error from
the taxonomy in section 5. Errors carry no consensus data beyond their
class. Cost accounting rules are in [COSTS.md](COSTS.md), the constants
below are cited from its table.

### 3.1 Atom program: path lookup

An atom program is a **path** into `env`, read as an unsigned
big-endian integer (leading zero bytes are allowed and costed).

- Path 0 (any encoding, including nil) returns nil.
- Otherwise, ignore the highest set bit and walk the remaining bits
  from least significant to most significant: bit 0 steps to the first
  (left) child, bit 1 steps to the rest (right) child. The value
  arrived at is the result. Path 1 is the whole environment.
- Stepping into an atom raises `path_into_atom`.
- Cost: `40 + 4 * max(1, bit_length(path)) + 4 * leading_zero_bytes`.
- The walk precedes the charge: `path_into_atom` is reported
  regardless of the remaining budget, and a successful lookup's cost
  is charged and checked after the walk completes.

### 3.2 Pair program: operator application

For a program `(op . args)`, in this exact sequence:

1. If `op` is a pair, raise `operator_not_atom`, uncharged
   (divergence D4).
2. If `op` is the atom `0x01` (**quote**), charge 20 and return
   `args`, exactly as given, unevaluated. There is no arity
   constraint: `(q . X)` returns X whether X is an atom, pair, or
   nil.
3. `args` must be a proper list, else `bad_arg_list`, raised before
   any charge for this application.
4. Identify the operator. Opcode matching is exact on the atom bytes:
   a redundantly encoded integer such as `0x0010` is not opcode
   `0x10`. Two atom families are **reserved**: the empty atom, and
   every atom of two or more bytes whose first two bytes are
   `0xff 0xff`. An atom that is neither in the operator table
   (section 4) nor reserved raises `unknown_operator`, uncharged
   (divergence D3). Otherwise (a table operator, apply, or a reserved
   atom) charge the dispatch cost 1 now, before any argument is
   evaluated.
5. Evaluate each argument in the same environment, **right to left**
   (the CLVM stack-machine order). The order is consensus-visible:
   when more than one argument fails, the error of the rightmost
   failing argument is the one raised, and cost accrues in evaluation
   order against the budget.
6. Apply. All application-time errors come after every argument has
   evaluated, so argument errors always win:
   - A reserved atom (the empty atom or the `0xffff` prefix family)
     raises `reserved_operator` here, not at identification: its
     dispatch cost is charged and its arguments evaluate first, so a
     raising argument's error wins.
   - `0x02` (**apply**) checks its arity (exactly 2) here, uncharged.
     Its cost 90 then accrues without an immediate budget check: the
     check rides on the applied program's first charge, so pre-charge
     failures inside the applied program (a path walk into an atom,
     an improper argument list) are reported even when the accrued
     cost already exceeds the budget. Such a charge always exists,
     because every program charges before it completes (a path
     lookup, a quote, or a dispatch cost), so no program can succeed
     with an accrued cost above the budget. Apply then evaluates the first
     result as a program with the second result as its environment,
     and that evaluation's result or error is the apply's.
   - A table operator checks arity, validates arguments, and charges
     per [COSTS.md](COSTS.md), in the per-operator interleaving
     specified there.

### 3.3 Cost budget

Cost accrues as evaluation proceeds and is checked against `max_cost`
at every charge. The budget is inclusive: a program whose total cost
equals `max_cost` exactly succeeds. Exceeding it raises
`cost_exceeded`.

`max_cost` is a nonnegative integer. In the consensus interface it is
an unsigned 64-bit quantity, derived from transaction weight in the
Phase 4 mapping. The Python reference accepts any nonnegative Python
integer and does not enforce the 64-bit bound, the hardened
implementation will. A budget of zero is a real budget: every program
charges at least once before completing, so no program succeeds under
a zero budget. A program whose uncharged checks fail first (a path
walk into an atom, an improper argument list, an unknown operator)
reports that error, every other program reports `cost_exceeded`. Both
CLVM oracles instead treat a zero `max_cost` as unlimited (divergence
D7).

**The charge-before-completion invariant.** Every program charges at
least once before it completes: a path lookup charges after its walk,
a quote charges 20, and every other application either fails or
charges the dispatch cost 1 before its operator runs. Apply's
deferred budget check (section 3.2) and the zero-budget rule above
both rest on this invariant, and every future operator and special
form must preserve it. As a backstop, `run` checks the accrued cost
against the budget once more when evaluation completes. The backstop
cannot fire while the invariant holds, so no vector can pin it. If a
future change broke the invariant, the backstop would turn an
over-budget success, a soundness failure, into `cost_exceeded`,
failing closed.

## 4. Operator table

The operator table is complete for v0: the core specials, the tree
ops family, the arithmetic family, the bytes and strings family, the
bitwise family, the boolean family, and the crypto family (`sha256`,
`secp_verify`, and `sha256tree`, divergences D2 and D9).

| Opcode | Name | Arity | Semantics |
| --- | --- | --- | --- |
| `0x01` | `q` quote | none | Returns its unevaluated tail. Section 3.2. |
| `0x02` | `a` apply | 2 | Evaluates result 1 as a program with result 2 as environment. |
| `0x03` | `i` if | 3 | Selects on the first argument: nil selects the third argument, any other value selects the second. All three arguments are evaluated first, there is no lazy branch. |
| `0x04` | `c` cons | 2 | Builds the pair `(first . second)`. |
| `0x05` | `f` first | 1 | The left cell of a pair argument. An atom argument raises `arg_not_pair`. |
| `0x06` | `r` rest | 1 | The right cell of a pair argument. An atom argument raises `arg_not_pair`. |
| `0x07` | `l` listp | 1 | TRUE if the argument is a pair, nil if it is an atom. |
| `0x08` | `x` raise | any | Evaluates its arguments, then raises `user_raise`. Never returns. |
| `0x09` | `=` equal | 2 | Byte equality of two atoms: TRUE if identical, nil otherwise. A pair argument raises `arg_not_atom`. |
| `0x0a` | `>s` greater-bytes | 2 | Unsigned lexicographic comparison of two atoms' bytes, a proper prefix sorting before the longer atom: TRUE if the first is greater, nil otherwise. |
| `0x0b` | `sha256` | 0 or more | The SHA-256 digest of the concatenation of its atom arguments, in argument order. No arguments hashes the empty string. |
| `0x0c` | `substr` | 2 or 3 | The slice of an atom from a start index up to but not including an end index, which defaults to the atom's length. |
| `0x0d` | `strlen` | 1 | The byte length of an atom, as a minimally encoded integer. |
| `0x0e` | `concat` | 0 or more | The concatenation of its atom arguments, in argument order. No arguments gives nil. |
| `0x0f` | `secp_verify` | 3 | `(secp_verify pubkey msg sig)`: BIP340 Schnorr verification over secp256k1. TRUE on a valid signature, nil on an empty signature without verification, `secp_verify_failed` otherwise. Divergence D2. |
| `0x10` | `+` add | 0 or more | Sum of integer arguments. No arguments gives nil (zero). |
| `0x11` | `-` subtract | 0 or more | First argument minus the rest. No arguments gives nil, one argument returns it. |
| `0x12` | `*` multiply | 0 or more | Product. No arguments gives 1 (`0x01`). The running product is capped at 1024 magnitude bytes (below). |
| `0x13` | `/` divide | 2 | Floor division, truncating toward negative infinity. Divisor zero raises `div_by_zero`. See divergence D6. |
| `0x14` | `divmod` | 2 | Returns the pair `(quotient . remainder)` under floor division. Divisor zero raises `div_by_zero`. |
| `0x15` | `>` greater | 2 | Signed integer comparison. TRUE if the first argument is strictly greater, nil otherwise. |
| `0x16` | `ash` arithmetic shift | 2 | Shift of the value's integer reading by a signed count: positive shifts left, negative shifts right with sign extension. |
| `0x17` | `lsh` logical shift | 2 | Shift of the value's bytes read as an unsigned integer, by a signed count as for `ash`, the result re-encoded signed. |
| `0x18` | `logand` | 0 or more | Bitwise AND fold over sign-extended two's complement. No arguments gives -1. |
| `0x19` | `logior` | 0 or more | Bitwise inclusive-OR fold. No arguments gives nil. |
| `0x1a` | `logxor` | 0 or more | Bitwise exclusive-OR fold. No arguments gives nil. |
| `0x1b` | `lognot` | 1 | Bitwise complement, always `-(value + 1)`. |
| `0x20` | `not` | 1 | TRUE if the argument is nil, nil otherwise. |
| `0x21` | `any` | 0 or more | TRUE if at least one argument is not nil. No arguments gives nil. |
| `0x22` | `all` | 0 or more | TRUE if every argument is not nil. No arguments gives TRUE. |
| `0x3f` | `sha256tree` | 1 | The tree hash of its argument, atom or pair: an atom hashes as SHA-256 of `0x01` then the atom's bytes, a pair as SHA-256 of `0x02` then the first child's hash then the rest child's hash. Divergence D9. |

**Operand size limits**, raising `arg_too_long`:

| Operator | Limit |
| --- | --- |
| `*` | each argument atom at most 256 bytes |
| `/`, `divmod` | numerator at most 256 bytes, divisor at most 1024 bytes |
| every other operator | no limit |

The limit applies to the argument atom's length as given, redundant
encoding bytes included: a 257-byte atom encoding the value 2 is
rejected. The running product carries its own cap: after every
multiplication step the accumulator's magnitude byte length must not
exceed 1024, raising `arg_too_long`. Magnitude bytes count the
absolute value's bits divided by eight, rounded up, so a product of
exactly 2^8191 passes at 1024 magnitude bytes even though its encoded
atom is 1025 bytes. The cap tracks the running product only, never
any operand, and a later operand cannot repair a burst cap: a product
that exceeds 1024 magnitude bytes fails at that step even when the
next operand is zero. COSTS.md section 1 places each of these checks
among the operator's other checks and charges.

`substr` index arguments:

- An index must be an atom of at most four bytes. A longer atom or a
  pair raises `bad_index`.
- The index value is the signed big-endian two's-complement reading
  of the atom, the same reading integers get everywhere else (section
  1). The empty atom is index 0, and leading zero bytes are legal
  within the four-byte cap: `0x0000ffff` is 65535, while a five-byte
  encoding of the same value raises `bad_index`.
- The indices must satisfy `0 <= start <= end <= strlen(data)`, else
  `index_out_of_range`. A negative index is out of range, not a
  from-the-end reference. `start = end` gives nil.

A shift count follows the `substr` index rules: an atom of at most
four bytes read as a signed integer, redundant encoding bytes legal
within the cap, a pair or a longer atom raising `bad_index`. Its
magnitude is additionally capped at 65535, raising `shift_too_large`
beyond it in either direction.

`secp_verify` follows BIP 340's Verify algorithm exactly. `pubkey`
must be exactly 32 bytes, an x-only public key, `msg` exactly 32
bytes, and `sig` the empty atom or exactly 64 bytes. `msg` is the
exact 32 bytes signed, never hashed again by the operator.

## 5. Error taxonomy

Errors are consensus-relevant only as "the spend is invalid". The
classes exist so vectors and the diff harness can assert that BitLisp
fails for the same reason as the oracles. Oracle message columns are
informative, not normative.

| Code | Raised when | chia_rs message | clvm message |
| --- | --- | --- | --- |
| `bad_encoding` | Deserialization fails, or a result atom has no wire encoding (section 2) | bad encoding | (varies) |
| `path_into_atom` | Path lookup steps into an atom | path into atom | path into atom |
| `operator_not_atom` | Pair in operator position | (accepted, D4) | in ((X)...) syntax X must be lone atom |
| `reserved_operator` | A reserved atom in operator position: the empty atom, or two or more bytes starting `0xff 0xff` | Reserved operator | reserved operator |
| `unknown_operator` | Operator atom not in the table and not reserved | (accepted, D3) | (accepted, D3) |
| `bad_arg_list` | Operator arguments are not a proper list | (varies) | (varies) |
| `wrong_arg_count` | Operator arity violated | InvalidOperatorArg | (per-op message) |
| `arg_not_atom` | An atom-only operator (`=`, the integer family, the bytes family outside `substr`'s index positions, the bitwise family outside shift count positions, or the crypto family outside `sha256tree`) got a pair | InvalidOperatorArg | (per-op message) |
| `arg_not_pair` | `f` or `r` applied to an atom | InvalidOperatorArg: first/rest of non-cons | first/rest of non-cons |
| `arg_too_long` | Operand exceeds a section 4 size limit | InvalidOperatorArg | (absent, the `clvm` package has no operand limits) |
| `bad_index` | A `substr` index or a shift count argument is a pair or an atom longer than four bytes | (per-op) requires int32 args (with no leading zeros) | (per-op) requires int32 args |
| `index_out_of_range` | A `substr` index value is negative, past the end of the data, or an end before a start | Invalid Indices for Substring | invalid indices for substr |
| `shift_too_large` | An `ash` or `lsh` count's magnitude exceeds 65535 | Shift too large | shift too large |
| `div_by_zero` | Division or divmod by zero | Division by zero | div/divmod with 0 |
| `secp_verify_failed` | A `secp_verify` shape defect (pubkey not 32 bytes, message not 32 bytes, signature neither empty nor 64 bytes) or a failed BIP340 verification | (not in the intersection, D2) | (not in the intersection, D2) |
| `user_raise` | The `x` operator | clvm raise | clvm raise |
| `cost_exceeded` | Cost budget exceeded | cost exceeded or below zero | cost exceeded |

One message column is actively misleading: both oracles' `bad_index`
message claims to reject leading zeros, but both binaries accept
leading zero bytes on a `substr` index and on a shift count within
the four-byte cap, verified by probes and pinned by vectors. The
message text describes neither oracle's behavior and must not be
read back into the rule. The Python oracle additionally reports a
pair in a shift count position with its generic "requires int args"
message, indistinguishable from a pair in the value position, where
the consensus oracle distinguishes the two. The diff harness carries
a tolerance for that conflation.

