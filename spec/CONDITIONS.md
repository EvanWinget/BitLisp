# BitLisp Conditions

Status: normative and complete for v0. Every entry carries its
semantics, arguments, cost line, and validation rule reference.
Costs are charged under the accounting and charge order of
VALIDATION.md rule 5, with the constants in COSTS.md section 10.

A successful program evaluation yields a condition list. This document
specifies the encoding of that list and the per-condition rules: each
condition's arguments, their domains, and the claims, asserts,
message records, or fee reserves it produces. Everything that combines conditions
across inputs, checking them against the containing transaction, is
specified in [VALIDATION.md](VALIDATION.md).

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

## 2. Vocabulary v0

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
| `txid`, `tapleaf`, `merkleRoot`, `annex_hash`, `outputs_hash` | atom of exactly 32 bytes |
| `pubkey` | atom of exactly 32 bytes, an x-only public key |
| `internal_key` | atom of exactly 32 bytes. CREATE_OUTPUT_TAPROOT's must also satisfy its point derivation, ASSERT_MY_TAPTREE's is not checked to lift to a curve point |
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

After derivation, the claim is indistinguishable from a
`CREATE_OUTPUT` claim of the same content. In particular, a
`CREATE_OUTPUT_TAPROOT` claim and a `CREATE_OUTPUT` claim whose
`scriptPubKey` bytes equal `spk` carry equal content, and k such
claims require k distinct output slots under VALIDATION.md rule 1,
regardless of which opcode produced each claim.

### Signature asserts (`0x10` to `0x17`)

The eight conditions of this family assert that a BIP340 Schnorr
signature over secp256k1 accompanies the spend. Each carries three
operands, a public key, a message, and a signature, and is
satisfied exactly when the signature verifies for the public key
over the digest its entry defines. Verification is BIP340's
Verify algorithm, the relation VM.md's `secp_verify` entry pins
for a non-empty signature.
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

The binding fields commit to the same prevout data as the
participant specifiers of VALIDATION.md rule 3 and carry the
recombination-stability classes stated there: amount and
scriptPubKey are knowable when a program is written, the creating
txid and the outpoint exist only once the creating transaction is
final.

Failure of verification is the error `unsatisfied_sig_assert`. A
`pubkey` whose x coordinate lifts to no curve point fails
verification with that error, as the `secp_verify` relation
defines: it is not an operand shape defect.

### Time asserts (`0x20` to `0x23`)

The four conditions of this family assert facts about the
transaction's locktime machinery: the transaction-level `locktime`
field, the spending input's own `sequence` field, and the
transaction's `version`. Base consensus already enforces these
fields against the chain, so a satisfied assert means the chain
rules themselves prevent early confirmation. No condition in this
family reads the chain, and validation remains a pure function of
the transaction.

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

Failure of a locktime assert is the error
`unsatisfied_locktime_assert`. Failure of a sequence assert is the
error `unsatisfied_sequence_assert`.

This family is stage 4 work: every assert reads a
transaction-level field (`locktime` or `version`), so its outcome
can change when spends are recombined into a different
transaction. The composition guarantee states the discipline under
which recombination preserves it.

### ASSERT_LOCKTIME_HEIGHT (`0x20`)

**Semantics.** Claims nothing. Asserts all of the following, with
`unsatisfied_locktime_assert` on violation:

- the spending input's own sequence is not final,
- the transaction's `locktime` is height-typed,
- `locktime` >= `height`.

### ASSERT_LOCKTIME_TIME (`0x21`)

**Semantics.** Claims nothing. Asserts all of the following, with
`unsatisfied_locktime_assert` on violation:

- the spending input's own sequence is not final,
- the transaction's `locktime` is time-typed,
- `locktime` >= `time`.

### ASSERT_SEQUENCE_HEIGHT (`0x22`)

**Semantics.** Claims nothing. Asserts all of the following, with
`unsatisfied_sequence_assert` on violation:

- the transaction's `version` is at least 2, compared unsigned as
  the transaction view defines the field,
- the spending input's own sequence has the disable flag clear,
- that sequence's type flag is clear (the value counts blocks),
- that sequence's value is at least `blocks`.

### ASSERT_SEQUENCE_TIME (`0x23`)

**Semantics.** Claims nothing. Asserts all of the following, with
`unsatisfied_sequence_assert` on violation:

- the transaction's `version` is at least 2, compared unsigned as
  the transaction view defines the field,
- the spending input's own sequence has the disable flag clear,
- that sequence's type flag is set (the value counts 512-second
  units),
- that sequence's value is at least `units`.

### Self asserts (`0x30` to `0x33`, `0x38`, `0x39`)

The six conditions of this family assert facts of the spending
input's own prevout data, execution identity, and witness: the
outpoint it consumes, the creating txid, the spent scriptPubKey,
the amount, the internal key and merkle root its control block
carries, and the hash of the annex its witness carries.
Every assert is an equality against that input's own data in the
transaction view. Nothing in this family reads another input, an
output slot, or a transaction-level field.

This family is stage 2 work: each assert reads only the spent
output's own data and the spend's own execution identity, both of
which travel with the spend, so recombining spends into a
different transaction never changes an outcome, and the
composition guarantee stated in VALIDATION.md's claims and
asserts preamble holds for this family with no discipline
required. The operands carry the
recombination-stability classes VALIDATION.md rule 3 states for
its specifier fields, with the internal key in the content class
beside the merkle root: amount, scriptPubKey, the merkle root, and
the internal key are knowable when a program is written, the
creating txid and the outpoint exist only once the creating
transaction is final.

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

A satisfied assert proves the spent output is the taproot output
of `internal_key` tweaked with `merkle_root`. On an input whose
spent scriptPubKey is the taproot output of its `internalKey`
tweaked with its `merkleRoot`, the shape of every input base
consensus admits, this assert over an operand pair and an
ASSERT_MY_SCRIPTPUBKEY carrying the scriptPubKey that pair
derives are satisfied together, except where two distinct operand
pairs derive one output key. The transaction view does not
require that shape, so on a view input whose scriptPubKey and
identity disagree only this assert reads the identity.

### ASSERT_MY_ANNEX (`0x39`)

**Semantics.** Claims nothing. Asserts that the spending input's
witness carries an annex whose hash equals `annex_hash`
byte-exact, read from the transaction view's `annexHash` field
(`unsatisfied_annex_assert`). The hash is
`sha256(compact_size(len(annex)) || annex)` over the annex
element's bytes including its leading `0x50` byte, the `sha_annex`
value of BIP341. An input without an annex carries no `annexHash`
and fails the assert.

The annex is admitted only under this assert: an input whose
witness carries an annex and whose condition list holds no
ASSERT_MY_ANNEX is invalid (`unasserted_annex`, SPEC.md section
3.4). No rule reads the annex's content. The assert commits the
spending input to the annex bytes it chose, so no third party can
attach, remove, or alter an annex without invalidating the spend.

### Message family (`0x40` to `0x43`)

The four conditions of this family coordinate the inputs of a
single transaction. The addressed pair produces the message
records of VALIDATION.md rule 3, a demand that a matching
counterpart condition exist in the same transaction. The broadcast
pair produces and reads announcements, ordinary asserts over facts
other inputs create. Nothing in this family outlives the
transaction. This family is the first vocabulary that constrains
the transaction outside the claim and assert sorts, and the first
whose conditions' removal from a valid transaction can invalidate
it: a lone half of a pair, or the only announcement an assert
reads.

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

**Semantics.** Contributes weight +1 to the message record (self
specifier at the assurer half of `mode`, argument specifier at
the requirer half, `message`) in the ledger of VALIDATION.md rule
3. Claims nothing and asserts nothing. The assurer half always
describes the emitting input, filled from its own prevout data
and execution identity, never from operands. The ledger must balance exactly, so an
ASSURE without its REQUIRE invalidates the transaction
(`unbalanced_message`): this condition demands as much as it
offers.

### REQUIRE (`0x43`)

**Semantics.** Contributes weight -1 to the message record
(argument specifier at the assurer half of `mode`, self specifier
at the requirer half, `message`) in the ledger of VALIDATION.md
rule 3. Claims nothing and asserts nothing. The requirer half
always describes the emitting input, filled from its own prevout
data and execution identity, never from operands. The ledger must balance exactly, so a
REQUIRE without its ASSURE invalidates the transaction
(`unbalanced_message`).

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

A seal exists to make a broadcast transaction immutable in the
mempool. Every other condition constrains only what it names, so
a spend whose input carries surplus value beyond its claims can
be rebuilt in flight with a grafted output capturing the surplus,
every original condition still holding. A satisfied seal makes
any such rebuild fail: altering the transaction changes the
quantity the seal reads.

A transaction carrying any condition of this family is excluded
from the composition guarantee of VALIDATION.md by that
guarantee's own hypothesis: sealing is a declared demand for
unbatchability, and concatenation changes every txid and every
outputs hash.

Both conditions are asserts under VALIDATION.md rule 4: identical
occurrences hold or fail together wherever they appear, since the
facts read are transaction-wide. Occurrences with differing
operands are checked independently, and two SEAL conditions with
differing operands can never both hold. Failure of either assert
is the error `unsatisfied_seal_assert`.

This family is stage 4 work: both quantities are derived from the
assembled transaction, so recombining spends into a different
transaction changes them by construction.

**Guidance for program authors (not consensus).** A seal operand
arrives in the solution, and the solution is witness data no rule
protects from rewriting. A seal whose operand no signature
commits to therefore seals nothing: whoever rebuilds the
transaction substitutes the matching operand in the same motion.
Compose the seal into a signed message, such as the hash of a
delegated program that emits it. One binding signature anywhere
in the transaction suffices, whichever input carries the seal,
because the facts read are transaction-wide. A transaction
spendable with no signature at all is re-solvable by anyone in
full and has no immutability for any condition to provide. Choose
the variant by posture: SEAL_OUTPUTS holds the outputs fixed and
leaves the input side open, so a later-added input can only raise
the fee, while SEAL forbids every alteration including that one.

### SEAL (`0x60`)

**Semantics.** Claims nothing. Asserts that the spending
transaction's own txid, in the byte order outpoints carry, equals
`txid` byte-exact (`unsatisfied_seal_assert`). The operand names the containing
transaction, where ASSERT_MY_TXID names the past one that created
the spent output. A satisfied SEAL fixes every non-witness byte
of the transaction: the version, every input's outpoint,
scriptSig, and sequence, every output slot's content and order,
and the locktime. SEAL asserts strictly more than SEAL_OUTPUTS:
the txid commits to the outputs hash's preimage.

### SEAL_OUTPUTS (`0x61`)

**Semantics.** Claims nothing. Asserts that the spending
transaction's outputs hash equals `outputs_hash` byte-exact
(`unsatisfied_seal_assert`). A satisfied SEAL_OUTPUTS fixes every
output slot's content and order and nothing else: the version,
the locktime, and the input list, including which inputs exist,
stay unconstrained.
