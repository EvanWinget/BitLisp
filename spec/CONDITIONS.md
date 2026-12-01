# BitLisp Conditions

Status: normative and complete for v0. The vocabulary table
carries each condition's arguments, cost line, and validation rule
reference, and its entry the semantics.
Costs are charged under the accounting and charge order of
VALIDATION.md rule 5, with the constants in COSTS.md section 10.

A successful program evaluation yields a condition list. This document
specifies the encoding of that list and the per-condition rules: each
condition's arguments, their domains, and the claims, asserts,
message records, or fee reserves it produces. Everything that combines conditions
across inputs, checking them against the containing transaction, is
specified in [VALIDATION.md](VALIDATION.md).

Status: the transaction view, the claims-and-asserts principle,
the validation stages, and rules 1 through 8 are normative. Ground
rule 4: this layer gets invariants and adversarial vectors before
any feature work.

This document specifies how a validated spend's condition list is checked
against the containing Bitcoin transaction. The per-condition rules,
each condition's arguments, their domains, and what it produces, are
specified in [CONDITIONS.md](CONDITIONS.md).

Target property: a reviewer who has read only this document can predict
the outcome of every vector in `vectors/validation/`.

Every rule names the error code its violation raises. A
transaction that violates exactly one rule of the condition layer
is rejected with that rule's code, and vectors pin the code. A
transaction that violates more than one rule is invalid under
each of them, and an implementation conforms by rejecting it with
any violated rule's code. Rejection is the consensus outcome, the
code is diagnostic, and no vector pins the code of a transaction
violating more than one rule.

## 1. Condition list encoding

A successful program evaluation yields a value that must satisfy every
rule in this section. Any violation invalidates the spend with the
error code named in parentheses. Every condition-layer error code is
named in this document or in VALIDATION.md at the rule that raises it.

The result must be a proper nil-terminated list (`bad_condition_list`).
Each element is one condition and must itself be a proper list with at
least one element (`bad_condition_list`).

The first element of a condition is its opcode. The opcode must be an
atom of exactly one byte (`bad_condition_opcode`). The opcode's value
selects one of three tiers:

| value | tier |
| --- | --- |
| `0x00` | invalid |
| `0x01` to `0x7f`, listed in the vocabulary table (section 2) | assigned |
| `0x01` to `0x7f`, not listed in the vocabulary table | invalid |
| `0x80` to `0xff` | reserved |

An invalid opcode invalidates the spend (`bad_condition_opcode`).

An assigned condition must have exactly the argument count its
vocabulary entry states (`bad_condition_arity`), and every argument
must satisfy its entry's type, encoding, and range rules
(`bad_condition_arg`). Arguments are atoms unless the entry states
otherwise. Integer arguments use the minimal integer encoding of
VM.md section 1 and are rejected if non-minimal (`bad_condition_arg`).

Argument checks run in a fixed order: the argument count first,
then each argument in order. Where the count depends on a `mode`
argument, a count below the entry's fixed arguments (two for ASSURE
and REQUIRE, three for ASSERT_ANNOUNCEMENT) rejects first, then the
mode, then the mode-dependent exact count, then each remaining
argument in order.

A reserved condition is accepted without enforcing any semantics,
under the shape rules of VALIDATION.md rule 6.

The vocabulary is laid out in family blocks. Codes inside a family
block without a vocabulary entry are invalid, not reserved:

| range | family |
| --- | --- |
| `0x01` to `0x0f` | output creation |
| `0x10` to `0x1f` | signature asserts |
| `0x20` to `0x2f` | time asserts |
| `0x30` to `0x3f` | self asserts |
| `0x40` to `0x4f` | messages |
| `0x50` to `0x5f` | fees |
| `0x60` to `0x6f` | seals |
| `0x70` to `0x7f` | unallocated, invalid |

### Reserved conditions (rule 6)

Opcodes `0x80` to `0xff` are reserved. A reserved condition is
`(opcode cost arg...)`: the opcode, a declared cost, then zero or
more further arguments. A reserved condition with no arguments is
rejected (`bad_condition_arity`).

The declared cost must be an atom carrying a minimally encoded
non-negative integer (`bad_condition_arg`) with
cost >= RESERVED_COST_FLOOR, where RESERVED_COST_FLOOR is 500
(`reserved_cost_too_low`). The declared cost counts against the
spend's cost total under rule 5's accounting: it is charged after
the declared cost's own checks, floor included, and vectors pin
the charge. Arguments after the cost are unconstrained: any
count, any shapes, including pairs.

No semantics are enforced. A reserved condition constrains nothing
about the transaction.

A future assignment of a reserved opcode must only tighten validity,
must keep charging exactly the declared cost, and must require the
declared cost to be at least the assigned operation's cost-table
entry.

## 2. Transaction view

Validation is a pure function of the transaction below. No other
data influences any rule in this document. The time asserts of
`spec/CONDITIONS.md` compare against the transaction's own
locktime, sequence, and version fields, which base consensus
enforces against the chain. No rule reads the chain.

A transaction is:

- `version`, a 32-bit unsigned integer. Base consensus compares
  the field unsigned in its locktime rules, and this document
  follows it, so wire versions with the top bit set are large
  values, never negative ones.
- `locktime`, a 32-bit unsigned integer
- `inputs`, an ordered list. Each input carries the outpoint it
  consumes (a 32-byte txid and a 32-bit index), the consumed output's
  `scriptPubKey` and `amount`, a 32-bit `sequence`, and a
  `scriptSig`, the legacy signature field, empty for every segwit
  input. A BitLisp input additionally carries the condition list its
  evaluation produced and its execution identity: `tapleaf`, the
  32-byte leaf hash of the executing leaf, `merkleRoot`, the
  32-byte merkle root of the spending path, and `internalKey`, the
  32-byte x-only internal key the control block carries, and, when
  its witness carries an annex, `annexHash`, the 32-byte
  `sha_annex` digest of BIP341 over it, absent otherwise. This
  document takes the triple as authenticated, as SPEC.md section
  2.3 states, and derives nothing from it: no rule recomputes the
  scriptPubKey from the key and the root. No rule reads the triple
  or `annexHash` from an input without a condition list, which may
  carry them or not.
- `outputs`, an ordered list of slots. Each slot's content is the
  pair (`scriptPubKey`, `amount`). Slots are addressed by index.

Two quantities are derived from these fields, the way rule 7
derives the fee. The transaction's **txid** is the double-SHA256
of its serialization without witness data, in Bitcoin's wire
encoding: the 4-byte little-endian version, the input count, each
input's outpoint (32 txid bytes then the 4-byte little-endian
index), length-prefixed `scriptSig`, and 4-byte little-endian
`sequence`, the output count, each slot's 8-byte little-endian
`amount` and length-prefixed `scriptPubKey`, then the 4-byte
little-endian locktime. The counts and length prefixes use
Bitcoin's compact-size encoding: one byte for values below 253,
otherwise a prefix byte `0xfd`, `0xfe`, or `0xff` followed by the
value in 2, 4, or 8 little-endian bytes respectively. The
transaction's **outputs hash** is the single SHA256 of the
concatenated wire serialization of every output slot in order,
each slot's 8-byte little-endian `amount` then its
length-prefixed `scriptPubKey`, with no count prefix. This is the
`sha_outputs` value of BIP 341, which base consensus computes for
every taproot sighash. Witness data enters neither derivation, so
a BitLisp input's program, solution, and signatures never change
either value.

Validation is defined only over transactions that satisfy Bitcoin's
base consensus rules. The reference transaction model enforces the
subset it represents: at least one input and one output, no outpoint
consumed by two inputs, every amount within 0 to MAX_MONEY, and the
sum of outputs not exceeding the sum of inputs. It enforces nothing
base consensus does not: in particular, an output slot's
scriptPubKey has no size bound, and a slot larger than any claimable
script is simply an unmatched slot.

## 3. Claims and asserts

A condition constrains the transaction through claims, asserts,
message records, and fee reserves, and in no other way. Each
vocabulary entry in `spec/CONDITIONS.md` states which of these it
produces. An entry may produce none: rule 6's reserved conditions
constrain nothing. Every condition, whatever it produces, charges
its cost against its input's budget under rule 5.

- A **claim** requires a resource of the transaction and consumes
  it. The output claims of rule 1 are the only claim kind defined
  so far. Validation assigns resources to claims injectively: each
  claim is assigned its own resource, called its **satisfier**,
  and no resource is assigned to two claims.
- An **assert** requires a fact to hold. A fact is a predicate
  over the transaction view and nothing else. Checking
  an assert assigns and consumes nothing. Any number of asserts,
  from one input or many, may read the same fact. The transaction
  is checked against every assert of every BitLisp input.
- A **message record** is a weighted entry, +1 or -1, in a
  per-transaction ledger that rule 3 defines and requires to
  balance exactly. Its counterpart is another condition, not a
  transaction resource, so it is neither a claim nor an assert.
  Satisfaction is consumed one for one as with a claim, but both
  directions demand: an unmatched ASSURE and an unmatched REQUIRE
  are equally invalid.
- A **fee reserve** demands that the transaction's fee reach a
  quantity. Reserves are counted, not idempotent: rule 7 sums
  every reserve of every BitLisp input and compares the fee
  against the total once. A reserve consumes no resource and is
  assigned no satisfier: the same fee covers every reserve
  jointly by covering their sum.

The implication runs one way only. No rule in this document
constrains a part of the transaction that no condition claims,
reads, records, or reserves against. An input that is not a
BitLisp input, a fact no assert reads, and the content of an
output slot no claim consumes are all unconstrained. When a
reserve is present, rule 7 reads every input's and every slot's
amount through the fee. When a seal condition of
`spec/CONDITIONS.md` is present, its assert reads every
non-witness byte of the transaction through the txid, or every
output slot through the outputs hash. Rule 2 states this as the
condition for validity.

**Composition guarantee.** Let two transactions each be valid
under this document, with no outpoint consumed in both, with no
seal condition of `spec/CONDITIONS.md` in any input's condition
list, and with locktime fields of the same type: both
height-typed or both time-typed. Their concatenation is the
inputs of both followed by the outputs of both, carrying the
greater of the two version fields and the greater of the two
locktime fields. If the concatenation satisfies the transaction
view's preconditions, then no rule in this document rejects it.
Every rule and every vocabulary entry must preserve this
property. A vocabulary entry whose assert reads a fact that a
concatenation satisfying these hypotheses can falsify, such as an
upper bound on a quantity that concatenation sums or an exact
count, must not be defined.

### The mixed-transaction rule (rule 2)

This rule performs no computation and defines no error. It states
what the rest of this document must leave unconstrained, and it
binds future rules exactly as it binds the current ones.

A transaction is valid under this document if and only if every
condition of every BitLisp input is well-formed (the encoding
rules of `spec/CONDITIONS.md` and rule 6, the stage 1 checks),
every input's charges are covered by its budget (rule 5),
every claim is assigned a satisfier, every assert holds, the
message ledger of rule 3 balances, and the fee covers rule 7's
reserve. No other property of the transaction's inputs and output
slots affects validity under this document.

### Duplicates and multiplicity (rule 4)

Two conditions are identical when their opcodes are equal and
their operands are equal, operand by operand, equal as trees with
corresponding atoms byte-exact. Identity is a property of the
condition alone.

The validator never merges, deduplicates, or collapses
conditions: every occurrence, identical or not, within one input
or across inputs, is checked by the rules of this document
individually. What duplication means therefore follows from what
the condition produces. Claims, message records, and fee reserves
are counted: each occurrence produces its own. Asserts are
idempotent within their input: identical occurrences in one
input's condition list hold or fail together. An entry defined as
an assert commits to that idempotence: no meaning may attach to
how many times it occurs in one condition list.

This rule performs no computation and defines no error.

## 4. Validation stages

Rules are organized into stages of strictly increasing context
through stage 4. A rule's stage states exactly what context can
invalidate its work, and no check reads more context than its
stage provides. Stage 5 adds no context beyond stage 2: its
checks read only the carrying input's own data and the
condition's operands.

1. Stateless per-spend work: the VM run, condition
   well-formedness, and condition costing.
2. Facts of the spent output's own data: outpoint, spent
   scriptPubKey, amount.
3. Chain-context facts: height and median time past. Deliberately
   empty in v0: no rule in this document reads them, and the time
   asserts read the transaction's own fields instead.
4. Whole-transaction work: claim assignment, cross-input pairing,
   facts of the assembled transaction's fields (version,
   locktime, and the spending inputs' sequences), and quantities
   derived from the assembled transaction (the fee, the txid, and
   the outputs hash).
5. Signature verification over the collected
   (public key, digest, signature) triples.

## 5. Per-condition costing (rule 5)

Every condition of a BitLisp input charges a cost against the same
budget its input's program evaluation drew on. One budget per input
covers the evaluation and its condition list. The budget semantics
are those of VM.md section 3.3: cost accrues as charges land, every
charge is checked inclusively, and the first charge the budget
cannot cover raises `cost_exceeded`. In the consensus interface the
budget arrives with the spend, and its provenance is the weight
mapping's question (COSTS.md section 9). No rule in this document
grants, extends, or shares a budget: budgets are per input, and no
other input's spending affects them.

Every charge is stage 1 work. The amount charged is a function of
the condition alone: the value of the constant its cost line in
`spec/CONDITIONS.md` names, stated in COSTS.md section 10, or, for
rule 6's reserved tier, the declared cost. There is no free tier
and no count cap: the budget is the only bound on how many
conditions an input carries.

Conditions charge in list order, the emitted order, and the list
is consumed element by element: the shape of the tail after
condition k, proper or improper, is examined only after condition
k parses and charges. For each condition, every check of the
condition's own encoding precedes its charge: the condition's own
list-shape check, the opcode tier check, then the argument count
and argument checks, in the order `spec/CONDITIONS.md` fixes. The
condition's whole cost then lands as one checked charge. The
derivation entry CREATE_OUTPUT_TAPROOT runs
its point derivation after the charge: its width checks are
argument checks and precede it, and its derivation failures
follow it, so a derivation defect is reported only when the
budget covers the charge. A reserved condition charges exactly its declared
cost, after the declared cost's own checks including rule 6's
floor.

Charging completes during the stage 1 parse, before any later
stage runs, and an implementation must preserve this order:
later-stage work runs only on inputs that have already paid for
their conditions.

## 6. Vocabulary v0

| opcode | condition | arguments | cost | validation |
| --- | --- | --- | --- | --- |
| `0x01` | `CREATE_OUTPUT` | `scriptPubKey`, `amount` | `CREATE_OUTPUT_COST` | rule 1 |
| `0x02` | `CREATE_OUTPUT_TAPROOT` | `internal_key`, `merkle_root`, `amount` | `CREATE_OUTPUT_COST + TAPROOT_TWEAK_COST` | rule 1, after its derivation |
| `0x10` | `ASSERT_SIG_MY_TXID` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x11` | `ASSERT_SIG_MY_SCRIPTPUBKEY` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x12` | `ASSERT_SIG_MY_AMOUNT` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x13` | `ASSERT_SIG_MY_SCRIPTPUBKEY_AMOUNT` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x14` | `ASSERT_SIG_MY_TXID_AMOUNT` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x15` | `ASSERT_SIG_MY_TXID_SCRIPTPUBKEY` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x16` | `ASSERT_SIG_RAW` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x17` | `ASSERT_SIG_MY_OUTPOINT` | `pubkey`, `message`, `signature` | `CONDITION_SIG_ASSERT_COST` | assert, rule 8, stage 5 |
| `0x20` | `ASSERT_LOCKTIME_HEIGHT` | `height` | `CONDITION_GENERIC_COST` | assert, stage 4 |
| `0x21` | `ASSERT_LOCKTIME_TIME` | `time` | `CONDITION_GENERIC_COST` | assert, stage 4 |
| `0x22` | `ASSERT_SEQUENCE_HEIGHT` | `blocks` | `CONDITION_GENERIC_COST` | assert, stage 4 |
| `0x23` | `ASSERT_SEQUENCE_TIME` | `units` | `CONDITION_GENERIC_COST` | assert, stage 4 |
| `0x30` | `ASSERT_MY_OUTPOINT` | `outpoint` | `CONDITION_GENERIC_COST` | assert, stage 2 |
| `0x31` | `ASSERT_MY_TXID` | `txid` | `CONDITION_GENERIC_COST` | assert, stage 2 |
| `0x32` | `ASSERT_MY_SCRIPTPUBKEY` | `scriptPubKey` | `CONDITION_GENERIC_COST` | assert, stage 2 |
| `0x33` | `ASSERT_MY_AMOUNT` | `amount` | `CONDITION_GENERIC_COST` | assert, stage 2 |
| `0x38` | `ASSERT_MY_TAPTREE` | `internal_key`, `merkle_root` | `CONDITION_GENERIC_COST` | assert, stage 2 |
| `0x39` | `ASSERT_MY_ANNEX` | `annex_hash` | `CONDITION_GENERIC_COST` | assert, stage 2 |
| `0x40` | `ANNOUNCE` | `namespace`, `payload` | `CONDITION_MESSAGE_COST` | rule 3, announcements, stage 4 |
| `0x41` | `ASSERT_ANNOUNCEMENT` | `mode`, `namespace`, `payload`, `announcer...` | `CONDITION_MESSAGE_COST` | rule 3, announcements, stage 4 |
| `0x42` | `ASSURE` | `mode`, `message`, `requirer...` | `CONDITION_MESSAGE_COST` | rule 3, the message ledger, stage 4 |
| `0x43` | `REQUIRE` | `mode`, `message`, `assurer...` | `CONDITION_MESSAGE_COST` | rule 3, the message ledger, stage 4 |
| `0x50` | `RESERVE_FEE` | `reserve` | `CONDITION_GENERIC_COST` | rule 7, stage 4 |
| `0x60` | `SEAL` | `txid` | `CONDITION_GENERIC_COST` | assert, stage 4 |
| `0x61` | `SEAL_OUTPUTS` | `outputs_hash` | `CONDITION_GENERIC_COST` | assert, stage 4 |

A condition is the list `(opcode argument...)` with exactly the
arguments its row names, in order. Each argument's domain follows
from its name, and a violation is `bad_condition_arg`:

| argument | domain |
| --- | --- |
| `amount`, `reserve` | minimally encoded integer, 0 to 2,100,000,000,000,000 (MAX_MONEY, in satoshis) |
| `scriptPubKey` | atom of 0 to 10,000 bytes. As CREATE_OUTPUT's claim content the empty atom is rejected |
| `txid`, `annex_hash`, `outputs_hash`, and the specifier operands `tapleaf` and `merkleRoot` | atom of exactly 32 bytes |
| `pubkey` | atom of exactly 32 bytes, an x-only public key |
| `internal_key` | atom of exactly 32 bytes. CREATE_OUTPUT_TAPROOT's must also satisfy its point derivation, which runs after the condition's charge (VALIDATION.md rule 5). ASSERT_MY_TAPTREE's is not checked to lift to a curve point |
| `merkle_root` | atom of exactly 32 bytes, or for CREATE_OUTPUT_TAPROOT of exactly 0 or exactly 32 bytes |
| `outpoint` | atom of exactly 36 bytes: the consumed outpoint's 32 txid bytes followed by its 32-bit index in little-endian byte order, the wire serialization |
| `signature` | atom of exactly 64 bytes |
| `message`, `namespace`, `payload` | atom of 0 to 1024 bytes |
| `height` | minimally encoded integer, 0 <= height < 500,000,000 |
| `time` | minimally encoded integer, 500,000,000 <= time <= 4,294,967,295 |
| `blocks`, `units` | minimally encoded integer, 0 to 65,535, `units` counting 512-second units |
| `mode` | minimally encoded integer, 0 to 31 for ASSERT_ANNOUNCEMENT, a commitment value, and 0 to 1023 for ASSURE and REQUIRE |
| `announcer...`, `requirer...`, `assurer...` | the specifier operands VALIDATION.md rule 3 states for a commitment value, in rule 3's order, each with the domain of its name: for `announcer...` the value is `mode`, for `requirer...` the requirer half of `mode`, for `assurer...` the assurer half |

The cost column is the entry's cost line: a constant of COSTS.md
section 10, charged once per occurrence under VALIDATION.md rule 5.
The validation column names the VALIDATION.md rule the entry is
checked under and its stage. An assert is checked under the assert
clause of VALIDATION.md (claims and asserts, rule 2).

### Injective multiset output matching (rule 1)

An **output claim** is a pair (`scriptPubKey`, `amount`) demanded of
the transaction's outputs. Each vocabulary entry states whether it
produces a claim. CREATE_OUTPUT produces exactly one claim, its own
argument pair. CREATE_OUTPUT_TAPROOT produces exactly one claim, the
pair (`spk`, `amount`) its entry derives. Nothing in this document
distinguishes which entry produced a claim.

Let C be the multiset of all output claims produced by all BitLisp
inputs of the transaction, and let O be the multiset of all output
slot contents. The transaction is valid under this rule if and only
if C is contained in O as a multiset: for every distinct pair p, the
number of claims equal to p is at most the number of slots whose
content equals p. Violation is the error `unsatisfied_output_claim`.

A claim matches a slot only by byte-exact equality of `scriptPubKey`
and numeric equality of `amount`. No rule in this document may
introduce a claim that matches by range, prefix, or any predicate
other than equality.

### CREATE_OUTPUT (`0x01`)

**Semantics.** Claims one output slot of the containing transaction
whose content is exactly (`scriptPubKey`, `amount`). Asserts nothing.
Claims are matched injectively across the whole transaction
under VALIDATION.md rule 1: k conditions carrying identical content
require k distinct output slots. Two identical CREATE_OUTPUT conditions
from one input are two claims.

The `amount` is part of the demanded content, not a debit from the
spending input. Validation never tracks which input's value funds which
slot. Value conservation is enforced transaction-wide by Bitcoin's
base rules, and an input's own value is unrelated to the amounts its
conditions claim.

### CREATE_OUTPUT_TAPROOT (`0x02`)

**Semantics.** Claims one output slot of the containing transaction
whose content is exactly (`spk`, `amount`). Asserts nothing. `spk` is
derived as follows:

- Let `P` be the secp256k1 point whose x coordinate is `internal_key`
  interpreted as a 32-byte big-endian integer and whose y coordinate
  is even. If no such point exists, the spend is invalid
  (`bad_condition_arg`).
- Let `t` be `tagged_hash("TapTweak", internal_key || merkle_root)`,
  where `tagged_hash(tag, m)` is `sha256(sha256(tag) || sha256(tag)
  || m)` with `tag` the ASCII bytes of the tag name. When
  `merkle_root` is the empty atom, the concatenation leaves
  `internal_key` alone and the tweak commits to no script tree.
- If `t`, interpreted as a 32-byte big-endian integer, is greater
  than or equal to the secp256k1 group order, the spend is invalid
  (`bad_condition_arg`).
- Let `Q = P + t*G`, where `G` is the secp256k1 generator. If `Q` is
  the point at infinity, the spend is invalid (`bad_condition_arg`).
- `spk` is the 34 bytes `0x51 0x20` followed by the x coordinate of
  `Q` as 32 big-endian bytes.

### Signature asserts (`0x10` to `0x17`)

The eight conditions of this family assert that a BIP340 Schnorr
signature over secp256k1 accompanies the spend. Each carries three
operands, a public key, a message, and a signature, and is
satisfied exactly when the signature verifies for the public key
over the digest its row of the family table defines. Verification
is BIP340's Verify algorithm, the relation VM.md's `secp_verify`
entry pins for a non-empty signature.
Every condition of this family is an assert: it claims nothing,
consumes nothing, and reads only its own operands and the carrying
input's own prevout data in the transaction view.

The digest of the variant with tag `tag` and binding data
`binding` is

`digest = tagged_hash(tag, binding || message)`

where `tagged_hash` is as defined in the CREATE_OUTPUT_TAPROOT
entry, `tag` is the ASCII bytes of the tag string, and `||` is
byte concatenation. Every binding field is fixed-length and
precedes the variable-length message, so equal digests imply
equal binding fields and equal messages.

| opcode | condition | tag | binding data |
| --- | --- | --- | --- |
| `0x10` | `ASSERT_SIG_MY_TXID` | `BitLisp/sig/my_txid` | `txid` |
| `0x11` | `ASSERT_SIG_MY_SCRIPTPUBKEY` | `BitLisp/sig/my_scriptpubkey` | `spk_hash` |
| `0x12` | `ASSERT_SIG_MY_AMOUNT` | `BitLisp/sig/my_amount` | `amount8` |
| `0x13` | `ASSERT_SIG_MY_SCRIPTPUBKEY_AMOUNT` | `BitLisp/sig/my_scriptpubkey_amount` | `spk_hash \|\| amount8` |
| `0x14` | `ASSERT_SIG_MY_TXID_AMOUNT` | `BitLisp/sig/my_txid_amount` | `txid \|\| amount8` |
| `0x15` | `ASSERT_SIG_MY_TXID_SCRIPTPUBKEY` | `BitLisp/sig/my_txid_scriptpubkey` | `txid \|\| spk_hash` |
| `0x16` | `ASSERT_SIG_RAW` | `BitLisp/sig/raw` | empty |
| `0x17` | `ASSERT_SIG_MY_OUTPOINT` | `BitLisp/sig/my_outpoint` | `outpoint` |

Binding fields, each read from the carrying input's own prevout
data in the transaction view:

- `txid` is the 32 txid bytes of the consumed outpoint, the
  creating txid as the ASSERT_MY_TXID entry defines it.
- `spk_hash` is the sha256 of the spent output's scriptPubKey,
  32 bytes.
- `amount8` is the spent output's amount as 8 bytes in
  little-endian byte order.
- `outpoint` is the consumed outpoint's 36 wire-serialization
  bytes: the 32 txid bytes followed by the 32-bit index in
  little-endian byte order.

ASSERT_SIG_RAW's binding data is empty: its digest commits to the
message alone, under its own tag.

Failure of verification is the error `unsatisfied_sig_assert`. A
`pubkey` whose x coordinate lifts to no curve point fails
verification with that error, as the `secp_verify` relation
defines: it is not an operand shape defect.

### Signature asserts (rule 8)

Each condition of the signature assert family of
`spec/CONDITIONS.md` is an assert whose fact is: the `signature`
operand is a valid BIP340 Schnorr signature by the `pubkey`
operand over the digest its row of that family's table defines.
The digest reads the condition's operands and the carrying input's
own prevout data, and nothing else. Violation is the error
`unsatisfied_sig_assert`.

These asserts follow rule 4's classification: every occurrence is
checked individually, and identical occurrences within one input
hold or fail together, because the fact reads only values every
such occurrence shares.

### Time asserts (`0x20` to `0x23`)

The four conditions of this family assert facts about the
transaction's locktime machinery: the transaction-level `locktime`
field, the spending input's own `sequence` field, and the
transaction's `version`.

Shared definitions, matching base consensus exactly:

- The `locktime` field is **height-typed** if its value is below
  500,000,000 and **time-typed** (Unix seconds) otherwise.
- The spending input's sequence is **final** if it equals
  `0xffffffff`. Base consensus ignores `locktime` when every input
  is final, so each locktime assert requires its own input to be
  non-final, which alone guarantees enforcement.
- A sequence encodes a relative lock in three parts: bit 31 is the
  **disable flag** (set means no relative lock), bit 22 is the
  **type flag** (clear means the value counts blocks, set means it
  counts 512-second units), and the low 16 bits are the **value**.
  Base consensus enforces relative locks only when the disable
  flag is clear and the transaction's version is at least 2.

Each condition claims nothing and asserts every clause of its
row, with the row's error on violation. `version` is compared
unsigned, as the transaction view defines the field.

| condition | asserts all of | error |
| --- | --- | --- |
| `ASSERT_LOCKTIME_HEIGHT` | the spending input's own sequence is not final, `locktime` is height-typed, `locktime` >= `height` | `unsatisfied_locktime_assert` |
| `ASSERT_LOCKTIME_TIME` | the spending input's own sequence is not final, `locktime` is time-typed, `locktime` >= `time` | `unsatisfied_locktime_assert` |
| `ASSERT_SEQUENCE_HEIGHT` | `version` is at least 2, the spending input's own sequence has the disable flag clear, its type flag is clear, its value is at least `blocks` | `unsatisfied_sequence_assert` |
| `ASSERT_SEQUENCE_TIME` | `version` is at least 2, the spending input's own sequence has the disable flag clear, its type flag is set, its value is at least `units` | `unsatisfied_sequence_assert` |

### Self asserts (`0x30` to `0x33`, `0x38`, `0x39`)

The six conditions of this family assert facts of the spending
input's own prevout data, execution identity, and witness: the
outpoint it consumes, the creating txid, the spent scriptPubKey,
the amount, the internal key and merkle root its control block
carries, and the hash of the annex its witness carries.
Every assert is an equality against that input's own data in the
transaction view. Nothing in this family reads another input, an
output slot, or a transaction-level field.

Failure of an assert reading the outpoint is the error
`unsatisfied_outpoint_assert`. Failure of an assert reading the
spent scriptPubKey is the error `unsatisfied_scriptpubkey_assert`.
Failure of an assert reading the amount is the error
`unsatisfied_amount_assert`. Failure of an assert reading the
execution identity is the error `unsatisfied_taptree_assert`.

### ASSERT_MY_OUTPOINT (`0x30`)

**Semantics.** Claims nothing. Asserts that the outpoint the
spending input consumes equals `outpoint` byte-exact
(`unsatisfied_outpoint_assert`).

### ASSERT_MY_TXID (`0x31`)

**Semantics.** Claims nothing. Asserts that the spending input's
creating txid, the txid half of the outpoint it consumes, equals
`txid` byte-exact (`unsatisfied_outpoint_assert`). This asserts
strictly less than ASSERT_MY_OUTPOINT: the output index is left
unconstrained.

### ASSERT_MY_SCRIPTPUBKEY (`0x32`)

**Semantics.** Claims nothing. Asserts that the spent output's
scriptPubKey equals `scriptPubKey` byte-exact
(`unsatisfied_scriptpubkey_assert`).

### ASSERT_MY_AMOUNT (`0x33`)

**Semantics.** Claims nothing. Asserts that the spent output's
amount equals `amount` numerically
(`unsatisfied_amount_assert`).

### ASSERT_MY_TAPTREE (`0x38`)

**Semantics.** Claims nothing. Asserts that the spending input's
`internalKey` equals `internal_key` byte-exact and its
`merkleRoot` equals `merkle_root` byte-exact, both read from the
execution identity of the transaction view
(`unsatisfied_taptree_assert`). No derivation runs: base
consensus has already lifted the key, tweaked it with the root,
and checked the result against the spent scriptPubKey.

### ASSERT_MY_ANNEX (`0x39`)

**Semantics.** Claims nothing. Asserts that the spending input's
`annexHash` in the transaction view equals `annex_hash` byte-exact
(`unsatisfied_annex_assert`). An input without an annex carries no
`annexHash` and fails the assert. SPEC.md section 3.4 defines the
hash and admits an annex only under this assert
(`unasserted_annex`).

### Message scoping (rule 3)

This rule defines the message ledger, the one structure in this
document where two conditions satisfy each other, and the
announcement facts that ASSERT_ANNOUNCEMENT reads. Everything in
this rule is scoped to the containing transaction. No message or
announcement exists outside it.

**Participant specifiers.** A specifier identifies an input's
prevout data and execution identity at a chosen precision. It is
a commitment value from 0 to 31 together with the fields that
value commits to. The value's low three bits select prevout
fields:

| low three bits | committed fields | operands, in order |
| --- | --- | --- |
| 0 | none | none |
| 1 | `amount` | `amount` |
| 2 | `scriptPubKey` | `scriptPubKey` |
| 3 | `scriptPubKey` and `amount` | `scriptPubKey`, `amount` |
| 4 | creating txid | `txid` |
| 5 | creating txid and `amount` | `txid`, `amount` |
| 6 | creating txid and `scriptPubKey` | `txid`, `scriptPubKey` |
| 7 | the outpoint | `outpoint` |

Bit 3 (value 8) additionally commits to the input's `tapleaf` and
bit 4 (value 16) to its `merkleRoot`, the two execution-identity
fields specifiers read. Each set bit appends its one
operand after the low bits' operands, `tapleaf` before
`merkleRoot`. Every combination is a valid commitment value: the
32 values are the 8 prevout rows composed with the 4
execution-identity subsets.

The creating txid of an input is the txid half of the outpoint it
consumes: the transaction that created a coin is the transaction
its outpoint names. Low bits 7 commit to the whole outpoint as a
single 36-byte value and are a distinct specifier, not the union
of the other prevout bits.

Two specifiers are equal if and only if their commitment values
are equal and their committed fields are equal, byte-exact for
scripts, txids, and outpoints, numeric for amounts.

The **self specifier** of an input at commitment value m fills
the committed fields from that input's own prevout data and
execution identity in the transaction view. Every input a self
specifier is built for is a BitLisp input, since only conditions
build them, so its execution-identity fields always exist. The
**argument specifier** fills the committed fields from condition
operands, in the operand order stated above.

**The message ledger.** Each ASSURE condition of an input
contributes weight +1 to the record (self specifier of that input
at the mode's assurer half, argument specifier at the requirer
half, `message`). Each REQUIRE condition of an input
contributes weight -1 to the record (argument specifier at the
assurer half, self specifier of that input at the requirer half,
`message`). The assurer half of the ten-bit mode is its high five
bits and the requirer half its low five bits, each a commitment
value: the mode is the assurer's commitment value times 32 plus
the requirer's.

The message ledger balances if and only if the
weights of every distinct record sum to zero, and a transaction
whose ledger does not balance is invalid, with the error
`unbalanced_message`. The announcements below are asserts and are
checked as asserts, not through the ledger.

**Announcements.** Each ANNOUNCE condition of an input creates the
announcement (that input, `namespace`, `payload`). An
ASSERT_ANNOUNCEMENT condition asserts that some single input
carries an ANNOUNCE condition whose `namespace` and `payload`
equal the assert's operands byte-exact, and that the same input's
self specifier at the assert's commitment value equals the
argument specifier. This is an ordinary assert:
it reads a fact of the transaction view, consumes nothing, and any
number of asserts may read the same announcement. An announcement
no assert reads constrains nothing. Violation is the error
`unsatisfied_announcement_assert`.

### Message family (`0x40` to `0x43`)

The four conditions of this family coordinate the inputs of a
single transaction. The addressed pair produces the message
records of VALIDATION.md rule 3, a demand that a matching
counterpart condition exist in the same transaction. The broadcast
pair produces and reads announcements, ordinary asserts over facts
other inputs create. Nothing in this family outlives the
transaction.

### ANNOUNCE (`0x40`)

**Semantics.** Claims nothing, asserts nothing, and contributes no
message record. Creates the announcement (announcing input,
`namespace`, `payload`) that ASSERT_ANNOUNCEMENT reads under
VALIDATION.md rule 3. The announcing input is carried with its
full prevout data, so an assert at any commitment value can match
it. An announcement no assert reads constrains nothing.

### ASSERT_ANNOUNCEMENT (`0x41`)

**Semantics.** Claims nothing. Asserts that some input of the
transaction carries an ANNOUNCE condition whose `namespace` and
`payload` equal this condition's operands byte-exact, and whose
self specifier at `mode` equals the argument specifier built
from `announcer...`. Any number of asserts, from one input or
many, may read the same announcement. Violation is
`unsatisfied_announcement_assert`.

### ASSURE (`0x42`)

**Semantics.** Contributes weight +1 to its record in the message
ledger of VALIDATION.md rule 3 (`unbalanced_message`). Claims
nothing and asserts nothing.

### REQUIRE (`0x43`)

**Semantics.** Contributes weight -1 to its record in the message
ledger of VALIDATION.md rule 3 (`unbalanced_message`). Claims
nothing and asserts nothing.

### The fee reserve (rule 7)

The transaction's **fee** is the sum of every input's amount
minus the sum of every output slot's amount. Every input and
every slot contributes, BitLisp or not, claimed or not. The
transaction view's preconditions make the fee well-defined and
non-negative.

Each RESERVE_FEE condition of a BitLisp input produces a **fee
reserve** of its operand's value. The transaction is valid under
this rule if and only if the fee is at least the sum of all fee
reserves (`insufficient_fee`). The sum and the comparison are
exact integer arithmetic: no width bounds them, and a sum no fee
can reach fails the comparison like any other. A transaction with
no fee reserve satisfies this rule: the fee is at least the empty
sum.

### RESERVE_FEE (`0x50`)

**Semantics.** Claims nothing, asserts nothing. Produces a fee
reserve of `reserve` satoshis. The transaction's fee must be at
least the sum of every fee reserve of every BitLisp input
(VALIDATION.md rule 7, `insufficient_fee`).

### Seals (`0x60` and `0x61`)

The two conditions of this family assert facts of the assembled
spending transaction itself: SEAL its txid, SEAL_OUTPUTS its
outputs hash, both quantities as the transaction view of
VALIDATION.md derives them. The txid excludes witness data, and a
BitLisp input's program, solution, and seal operand all live in
the witness, so the equality is well-defined and signatures added
to satisfy the signature asserts never change what a seal reads.

### SEAL (`0x60`)

**Semantics.** Claims nothing. Asserts that the spending
transaction's own txid, in the byte order outpoints carry, equals
`txid` byte-exact (`unsatisfied_seal_assert`). The operand names
the containing transaction, where ASSERT_MY_TXID names the past one
that created the spent output.

### SEAL_OUTPUTS (`0x61`)

**Semantics.** Claims nothing. Asserts that the spending
transaction's outputs hash equals `outputs_hash` byte-exact
(`unsatisfied_seal_assert`).

## 7. Invariants

The `hypothesis` suite in `python/tests/` must enforce the following
over generated transactions. Each invariant names the rule that makes
it enforceable, and lands with that rule:

- Value conservation on every accepted transaction (transaction view,
  enforced as a model precondition).
- No output satisfies two conditions, k identical claims require k
  distinct slots (rule 1).
- Validation is invariant under input reordering, output reordering,
  and condition-list reordering (rules 1 and 3). The seal family is
  the recorded exemption for input and output reordering: a seal
  reads the serialization order through the txid or the outputs
  hash. Condition-list reordering never changes an outcome, seals
  included.
- Removing a condition from a valid transaction never turns it
  invalid, and adding a condition to an invalid transaction never
  turns it valid: constraints only tighten (rule 1, scoped to claim
  and assert conditions: rule 3's family is the recorded exemption,
  a lone message half invalidates, a removed announcement can
  invalidate, an added one can validate, with its own invariants
  below).
- Removing a claimed output from a transaction whose claims exactly
  cover that output's content turns it invalid (rule 1).
- Metamorphic: mutating the content of any exactly-claimed output
  (amount off by one, script byte flip) causes rejection (rule 1).
- Adding an output slot to a valid transaction carrying no fee
  reserve and no seal condition never turns it invalid, and adding
  a non-BitLisp input to a valid transaction carrying no SEAL
  never turns it invalid: an added slot never raises the fee, an
  added input never lowers it, and the seal family is the recorded
  exemption because both additions change the txid and an added
  slot changes the outputs hash (rules 2 and 7, the merge
  invariant below is permanent).
- Merge: two valid transactions consuming disjoint outpoints,
  carrying no seal condition, with same-typed locktime fields,
  whose concatenation under the greater version and greater
  locktime the transaction view admits, concatenate into a valid
  transaction (composition guarantee).
- A transaction with no BitLisp inputs validates regardless of its
  shape (rule 2).
- An input's total condition cost equals the sum of its
  conditions' cost lines, is invariant under condition-list
  reordering, and never decreases when a condition is appended
  (rule 5).
- A well-formed condition list parses under a budget exactly when
  its total cost is at most the budget, the boundary passing: the
  budget is inclusive (rule 5).
- Increasing any time assert's operand never turns an invalid
  transaction valid, and decreasing it never turns a valid
  transaction invalid: asserts are monotone in their operand
  (time asserts).
- Metamorphic: on a valid transaction with a time assert, flipping
  the read field across the relevant boundary causes rejection,
  with locktime moved across the type threshold, the sequence
  disable flag set, or version dropped below 2 (time asserts).
- A self assert's outcome is unchanged by the transaction's
  version, locktime, its input's sequence, and the presence of
  unrelated inputs: the outcome is a function of the condition and
  its input's own prevout data and execution identity alone (self
  asserts).
- Whenever an ASSERT_MY_OUTPOINT is satisfied, the ASSERT_MY_TXID
  built from its operand's first 32 bytes is satisfied on the same
  input (self asserts).
- A lone self assert is satisfied exactly when each operand equals
  the field it reads, failing otherwise with its field's error
  (self asserts).
- An ASSERT_MY_TAPTREE's outcome is unchanged by the spent
  scriptPubKey: it reads the execution identity and nothing else
  (self asserts).
- An ASSERT_MY_ANNEX is satisfied exactly when its input carries
  an annex of its operand's hash, and an input carrying an annex
  is valid only when its list carries an ASSERT_MY_ANNEX (self
  asserts, SPEC.md section 3.4).
- On an input whose spent scriptPubKey is the taproot output of
  its `internalKey` tweaked with its `merkleRoot`, the shape of
  every input base consensus admits, ASSERT_MY_TAPTREE over an
  operand pair and an ASSERT_MY_SCRIPTPUBKEY carrying the
  scriptPubKey that pair derives are satisfied together, except
  where two distinct operand pairs derive one output key (self
  asserts).
- Adding a balanced ASSURE and REQUIRE pair to a valid
  transaction keeps it valid, and adding either half alone
  invalidates it (rule 3).
- Adding an ANNOUNCE to a valid transaction never invalidates it,
  and removing the only announcement an assert reads invalidates
  it (rule 3).
- Metamorphic: flipping any byte of a message payload, a
  namespace, or a committed specifier field of the only balancing
  pair causes rejection (rule 3).
- Duplicating any assert, ANNOUNCE, or reserved condition within
  its input's condition list never changes the outcome of a spend
  whose budget covers the duplicate's charge: valid stays valid,
  invalid stays invalid. The duplicate still charges its own cost
  under rule 5, so near the budget boundary the duplication can
  only turn the outcome into `cost_exceeded`, never into a new
  acceptance (rules 4 and 5). Copying a condition to a different
  input is not duplication in this sense: the copy reads its own
  input's fields and creates its own facts.
- Increasing a fee reserve's operand never turns an invalid
  transaction valid, and decreasing it never turns a valid
  transaction invalid (rule 7).
- Replacing a fee reserve with two whose operands sum to it,
  within one input or split across two BitLisp inputs, never
  changes the outcome of a spend whose budget covers the second
  reserve's charge: the split adds one condition and rule 5
  charges it, so near the budget boundary the split can only turn
  the outcome into `cost_exceeded` (rules 5 and 7).
- Metamorphic: on a valid transaction whose fee equals its
  summed reserve, raising any reserve operand by one causes
  rejection (rule 7).
- Metamorphic: on a valid transaction whose fee equals its
  summed reserve, appending an output slot of positive amount
  causes rejection (rule 7).
- A signature assert's outcome is unchanged by the transaction's
  version, locktime, sequences, outputs, and the presence of
  unrelated inputs: the outcome is a function of the condition
  and its carrying input's own prevout data alone (rule 8).
- Metamorphic: on a valid transaction carrying a satisfied
  signature assert, flipping any byte of its pubkey, message, or
  signature operand causes rejection (rule 8).
- Variant separation: a satisfied triple re-emitted at any other
  family opcode, operands identical, causes rejection: the
  per-variant tags never share a digest (rule 8).
- A lone seal is satisfied exactly when its operand equals the
  quantity it reads, the txid or the outputs hash, failing
  otherwise with the family's error (seals).
- Metamorphic: on a valid transaction carrying a satisfied seal,
  flipping any byte of the operand causes rejection, and so does
  any mutation that changes what the seal reads: for SEAL any
  change to the non-witness serialization, for SEAL_OUTPUTS any
  change to the serialized slot list, such as moving a slot past
  a slot of differing content (seals).
- A SEAL_OUTPUTS outcome is unchanged by the transaction's
  version, locktime, sequences, scriptSigs, and input list: the
  outcome is a function of the operand and the output slots alone
  (seals).
- Whenever a SEAL is satisfied, the SEAL_OUTPUTS carrying the
  transaction's outputs hash is satisfied on the same transaction:
  the txid commits to the outputs (seals).
- Sealed merge: concatenating a valid transaction carrying a
  satisfied seal with any other transaction is rejected: the
  satisfied operand equals the unmerged quantity, and
  concatenation appends inputs and outputs, so it changes every
  txid and every outputs hash (seals, the scoped merge invariant
  above keeps the guarantee for everything else).
