# BitLisp Execution Plan
## From evaluation to executable spec, measured artifacts, and hostile review

*July 26, 2026. Working plan for Evan + Claude Code (Fable 5).
Companion to `bitcoin-script-successor-evaluation.md`. This file is
the skeleton: phases, units, status, done-criteria, and dated
one-line decisions. Rationale lives in the record docs, PR
descriptions, and commit messages, and the full text of landed
entries in `plan-history.md`*

---

## Ground rules (apply to every phase)

1. **Spec before code.** No consensus-relevant behavior lands in the Python reference without a section in `/spec` it can cite. Every PR touching semantics references its spec section.
2. **Vectors are the source of truth between sessions.** Claude Code sessions are stateless; the vector corpus is not. Any behavior worth keeping becomes a vector the same day.
3. **Divergence is documented, never silent.** Anywhere BitLisp differs from CLVM, the divergence table says so and why.
4. **The novel layer gets adversarial treatment first.** The validation rules are the only part with no external reference. They get property-based invariants and theft-bug regression vectors before feature work.
5. **Nothing in Phases 0 to 3 depends on the hardened-implementation language.** The language is decided ahead of the gate: C++. No Phase 0 to 3 artifact may assume the language.
6. **Skeleton fixed, flesh just-in-time.** Binding from day 0: the ground rules, the phase ordering and dependencies, the done-criteria, and the decision gates with their pre-registered evidence. Everything else is indicative and re-planned when the preceding done-criterion clears. Changing the skeleton requires an explicit, recorded decision.

---

## Phase 0 — Repo bootstrap

**Goal:** a repo Claude Code can be productive in within one session.

- [x] `bitlisp` monorepo: `spec/`, `python/bitlisp/`, `vectors/` (vm, conditions, validation, upstream), `tools/`, `docs/`, CLAUDE.md, MIT license. CI from day 1: pytest, vector runner, hypothesis suite.
- [x] `bll-consensus` archived with a pointer; CI and scaffolding cherry-picked, no history fork.
- [x] Reference-material policy: oracle wheels pinned as dev-only deps, upstream vectors vendored as data with provenance headers, CI never fetches, `tools/fetch-references.sh` clones source into git-ignored `references/`. Every pin bump is a governance event: adopt, take, or decline, one reviewed commit with reasons. Reading upstream source is allowed under the three CLAUDE.md guardrails (amended 2026-07-26, decision by Evan).

**Done 2026-07-26:** CI green on an empty vector run, CLAUDE.md committed.

---

## Phase 1 — VM core via CLVM intersection

**Goal:** a minimal Python evaluator whose shared core is bit-for-bit CLVM-equivalent, with divergences enumerated.

- [x] Evaluator in `python/bitlisp/`, own code, the executable spec artifact.
- [x] Operator set in `VM.md`: CLVM core minus BLS, plus `secp_verify`, plus `sha256tree` (divergence D9, 2026-07-29, decision by Evan). Divergence table with rationale per row.
- [x] CLVM cost table inherited (`COSTS.md`), weight mapping stubbed for Phase 4.
- [x] Differential harness `tools/diff_clvm.py` against both oracle wheels; `secp_verify` against BIP340 vectors and the vendored Core test framework (`diff_secp.py`).
- [x] Chia's official intersection vectors imported; randomized corpus generator.

**Done 2026-07-29:** zero unexplained divergence over the intersection vectors and 10k-program corpora, divergence table complete, decisions in `docs/vm-record.md`.

**Claude Code fit:** excellent. One operator family per session, each ending with vectors committed.

---

## Phase 2 — Condition layer + the validation spec — *the crown*

**Goal:** the executable spec for the only consensus component that exists nowhere else.

- [x] `CONDITIONS.md` v0 vocabulary, closed 2026-08-09: 26 normative entries. CREATE_OUTPUT and CREATE_OUTPUT_TAPROOT, the signature asserts at `0x10` to `0x17`, the time asserts, the self asserts, the message family, RESERVE_FEE, and the seals. Every add, decline, and reversal along the way is a numbered decision in `docs/condition-record.md` (decisions 10 to 25, divergences C13 to C22).
- [x] Minimal Bitcoin tx model in Python, enough to validate against.
- [x] `VALIDATION.md` and its implementation, novelty first: injective multiset matching, the mixed-transaction rule with its composition guarantee, within-transaction message scoping, sort-bound dedup, and per-condition costing. Decisions 4, 11, 12, 14, 16, 19, and 25 in `docs/condition-record.md`. Every condition cost constant is PROVISIONAL until the Phase 4 measurement pass.
- [x] Invariant suite (hypothesis): conservation, matching injectivity, reorder invariance, removal monotonicity, metamorphic output mutations.
- [x] Adversarial regression corpus: 241 validation cases at close, the duplicate-CREATE_OUTPUT theft case as vector #1, each case citing its rule.
- [x] Chia cross-check subset translated family by family, provenance in `docs/condition-record.md` section 2.

**Done 2026-08-09:** 184 tests, 984 vector cases, lint and diff harness clean at a fresh seed. Owed forward: the fresh-reader predictability exercise transfers to Phase 5 hostile-review preparation.

- [x] **Amendment, 2026-08-18** (decision by Evan), landed 2026-08-20: the executing leaf's tapleaf hash and the spending path's merkle root join the message specifier table, and internal-key addressing is declined as attacker-satisfiable. Decisions 26 and 27.
- [x] **Amendment, 2026-08-22** (decision by Evan), landed 2026-08-23: `ASSERT_MY_TAPTREE` at 0x38, the identity assert at the generic condition cost, read from the control block base consensus authenticated. It replaced ASSERT_MY_TAPROOT, removed in its own PR. Decisions 28 and 29.

**Claude Code fit:** strong. Design decisions stay in Fable 5 sessions and land in spec prose first; Claude Code implements and generates vectors.

---

## Phase 3: Execution front end + language v0 + compiler

*Added 2026-07-30 and restructured into serial units 2026-08-09, decisions by Evan, recorded skeleton changes under ground rule 6.*

**Goal:** a human-usable execution front end over the Phase 2 engine, then a v0 authoring language and compiler good enough to write the four benchmark puzzles well, so every Phase 4 artifact is written in it. Tooling, not consensus: nothing in this phase changes `spec/` or `python/bitlisp/` behavior.

**Serial units, in order, one per session, each landing as its own reviewed PR:**

- [x] **Unit 0, the gate.** Decided 2026-08-10 (decision by Evan): the language and its compiler are written from scratch, in Python. Pre-registered overturn: a Phase 4 vbyte threshold missed by compiled output, cleared by hand-optimization, and traced to optimization infrastructure and not to a fixable code generation choice, reopens the fork-or-scratch question.
- [x] **Unit 1: parser and printer.** Landed 2026-08-11 (PR 46) as the assembler and disassembler, syntax stated in `docs/lang/syntax.md`. Decisions by Evan: unknown bare symbols rejected rather than becoming name bytes (2026-08-10), and the printer's decimal window is sign-split, eight bytes non-negative and two negative (2026-08-11).
- [x] **Unit 2: single-spend runner.** Landed 2026-08-14 (PR 48) as `bitlisp-run`. Decisions by Evan: brun's argument conventions and default budget, and the exit-code boundary, 1 for a consensus verdict and 2 for authoring input. Schema-aware condition rendering (2026-08-11). Pinned by a corpus replay test.
- [x] **Unit 3: REPL with stepper.** Landed 2026-08-15 (PR 49) as `bitlisp`, with `bitlisp-asm` and `bitlisp-disasm`, stated in `docs/lang/repl.md`. The debugger is a standalone DebugMachine in the tools package, the consensus loop untouched (decision by Evan, 2026-08-14).
- [x] **Unit 4: language core.** Landed 2026-08-15 (PR 50): the compiler, `bitlisp-compile`, and the language of `docs/lang/language.md`.
- [x] **Unit 5: currying and program identity.** Landed 2026-08-16 (PR 51): `curry`, `uncurry`, and the tree-hash flag, stated in `docs/lang/curry.md`.
- [x] **Unit 6: macros.** Landed 2026-08-16 (PR 52), reversed the same day by unit 6c.
- [x] **Unit 6b: includes and the compile-time forms.** Landed 2026-08-16: `include`, computed `defconstant`, and `defun-inline`.
- [x] **Unit 6c: the macro reversal.** Landed 2026-08-16 (decision by Evan): no macro system, with `assert`, `and`, and `or` as fixed compiler forms.
- [x] **Unit 6d: the forms two puzzles asked for.** Landed 2026-08-23: `let`, `list*`, the list library, and the shared puzzle test harness.
- [ ] **Unit 7: the benchmark puzzles, written in the language, as the acceptance artifact.** Landed: the vault (BIP-345 semantics plus keyless consolidation) and the singleton wrapper (PR 59, a constant scriptPubKey with state in a tagged OP_RETURN). Remaining, after unit 9: the payment pool, then the async offer, one PR per puzzle, written as plain functions and the fixed forms. The token study left the unit (2026-09-05, decision by Evan), built only if a reviewer asks.
- [x] **Unit 8: the commitment scheme.** Landed as PR 67 (the scheme, 2026-09-06) and PR 68 (the reference witness layer, merged 2026-11-29): leaf version 0xd0 (provisional until deployment), a leaf script that is the program's tree hash, four witness elements, the annex admitted only under ASSERT_MY_ANNEX, and `bitlisp-commit`. Decisions in `docs/commitment-record.md`.
- [ ] **Unit 9: the vault measured under unit 8** (added 2026-09-05, decision by Evan): every spend path's vbyte total recorded in the evaluation doc against the 526 vb gate, pass or miss. The number decides the pool's shape and the compiler question below. Landed 2026-11-29: the compiler's solution shape check (PR 69), the witness form of `bitlisp-run` and the REPL (PR 70), and a curry library 186 bytes smaller per program (PR 71). Owed: the tagged leaf and branch hashing library, the vault as per-path leaves, its measurement, and the singleton's re-pin. Ratified for the leaves (decision by Evan, 2026-11-29): a leaf guards only what it creates, and only a leaf that uses the root asserts it.

**Standing constraints:**

- **Language frozen** (2026-09-05, decision by Evan): no new special forms, library surfaces, or authoring conveniences until a puzzle shows a gap that costs witness bytes. One exception (2026-09-06): the tagged leaf and branch hashing library the commitment scheme requires of a successor builder. The one language question left open is code size: whether the compiler gains an optimizer (environment rebuild per call, `let` at one apply plus one cons per binding) or the benchmarks take the pre-registered hand-written fallback, decided on the unit 9 number. Direction, 2026-11-29 (decision by Evan): the language stays v0 and the compiler stays small, so program size is pursued first in how sources are written and how a puzzle is split across leaves. An infix reader is deferred.
- **Hard scope boundary.** v0 is a small s-expression language with Chialisp-class ergonomics, BitLisp-native, no BLS vocabulary. Out of scope: static types, a Rue-class frontend, editor tooling, optimization beyond the obvious. The typed v1 question is a separate gate after Phase 5 review, its dated ledger notes in `docs/plan-history.md`.
- **Compiler correctness story.** The compiler sits outside spec-before-code, but compiler bugs become fund-loss bugs for users: every construct gets compile-and-run tests against the reference VM, and every compiled benchmark puzzle is pinned as a vector the same day.
- **Fallback, pre-registered:** if v0 slips, Phase 4 proceeds with the stock Chialisp toolchain off-tree, constrained to the CLVM intersection. The stopgap never enters the tree. The fallback covers the language units only; the front end does not slip out of the phase.

**Done when:** the runner and the REPL with stepper ship, all four benchmark puzzles compile, run on the reference VM, and are pinned as vectors, the compiler test suite is green in CI, and a language reference doc exists that a puzzle author can use without reading the compiler, with its examples runnable through the REPL.

**Claude Code fit:** strong. Language-design decisions stay in Fable 5 sessions and land in the language reference doc before Claude Code implements them.

---

## Phase 4 — Measured artifacts + hardened-language gate

**Goal:** replace every (est.) in the evaluation doc; make the gate empirical; settle the hardened-impl structure.

- [ ] Serialize the benchmark puzzles. Measure bytes. The vault's first-order number moved to Phase 3 unit 9 (2026-09-05).
- [ ] One honest comparator, not eight (2026-09-05, decision by Evan): a CTV plus CSFS pool exit from the current public work, measured the same way as ours, replaces the roadmap's benchmark-per-candidate item. The other candidates keep their (est.) columns and the essay says so.
- [ ] The weight mapping before any "fits the gate" claim (2026-09-05): cost units are CLVM's and the gate is in vbytes, and nothing about fees can be said until the bridge exists.
- [ ] Measure what a transaction-parsing or fixed-width encoding operator family would remove from a lineage spend's cost and bytes before deciding one (added 2026-08-22, decision by Evan): the singleton's serialization library is the workload, and the preimage bytes stay in the witness either way.
- [ ] Revisit the taproot tweak operator condition-record decision 3 declined, at the asset token study (added 2026-08-22, decision by Evan): the singleton answers decision 3's objection, and the token decides whether state in the scriptPubKey is worth a point multiplication.
- [x] Commitment-hash utility for the front end: landed 2026-11-29 (PR 68) as `bitlisp-commit`.
- [ ] Compute actual vbyte totals vs the pre-registered thresholds (526 vb single exit @1B; amortization curve for k = 1..64; nested-pool exit).
- [ ] Witness-compression experiments as compiler features where possible; recompile, re-measure.
- [ ] If hand-optimization beats compiler output on a gate-relevant measurement, publish both numbers; the gap becomes a tracked language v1 requirement.
- [ ] Measure the guess-and-assert overhead per puzzle against direct asserts and the exit-gate thresholds (added 2026-08-06). Computed-over-context claims are an identified concentrated risk, settled by measurement.
- [ ] Condition-cost measurement pass (pre-registered 2026-08-09, decision 25): re-price every PROVISIONAL constant, isolate per-spend overhead (the C21 falsifier), run the set-growth model that can reintroduce a superlinear CREATE_OUTPUT schedule. Constants freeze at publication.
- [ ] Measure the reachable live-memory peak under the real budget mapping, then decide the peak-memory and evaluation-order question, entry 8 in `docs/vm-record.md` (added 2026-08-16, decision by Evan, skeleton change under ground rule 6).
- [x] Decide surplus-solution strictness, entry 9 in `docs/vm-record.md`, before the witness format freezes (added 2026-08-16, decision by Evan, skeleton change under ground rule 6). Decided 2026-09-06 with the commitment scheme: tolerated inside the solution element, strict at the element boundary, the compiler emitting shape checks by default (commitment-record decision 5).
- [ ] Update evaluation doc and essay numbers; a threshold that fails post-compression goes in the essay verbatim (publish the miss).
- [ ] **Decision gate, hardened implementation integration.** The language is settled: C++, in tree with the deployment target (2026-07-29, decision by Evan, skeleton change under ground rule 6; the FFI-seam rationale lives in that record). The deserializer and evaluator get libFuzzer differential fuzzing against the Python reference and the oracle wheels. The gate decides with Phase 4 evidence: in-tree module vs standalone library, Boost.Test harness, fuzz throughput. The language ADR is written at the gate.

**Done when:** zero (est.) markers remain in the evaluation doc; gate verdicts are measured; language ADR written.

---

## Phase 5 — Essay + hostile review (overlaps Phase 4)

**Goal:** the confidence experiment.

- [ ] Narrow hostile review of `spec/VALIDATION.md` now, not after Phase 4 (2026-09-05, decision by Evan): the validator is finished, it is the novel surface, and a structural finding there reworks everything built on it. One reader who wants it to be wrong, given the spec, the vector runner, and the invariant suites. The fresh-reader predictability exercise owed from Phase 2 runs as part of it.
- [ ] Essay from the evaluation doc spine, open problems stated plainly, at a tenth the length of the record docs.
- [ ] Publish `spec/` publicly with the essay.
- [ ] Website: bitlisp.org (bitlisp.com and .net redirect) serving the essay, rendered spec, and docs from a pinned commit. The site never gates sharing.
- [ ] In-web playground once the site exists: Pyodide running the real Python reference VM and the v0 compiler. A JavaScript reimplementation is explicitly rejected.
- [ ] Delving Bitcoin post; direct note to AJ with the measured artifacts and an invitation to break VALIDATION.md.
- [ ] Evaluation doc section on covenant emulation by a co-signer, in secure hardware or a federation (added 2026-11-29): a no-fork candidate measured on exit bytes and trust like the others, and a deployment path for these same programs before any fork.
- [ ] Track objections and revise the evaluation doc against them, including downward.
- [ ] Owed from Phase 2: the fresh-reader predictability exercise, folded into the validator review above (2026-09-05).

**Done when:** essay live; at least 3 substantive external technical responses engaged; the evaluation doc revised against actual objections.

---

## Phase 6 — Hardened implementation + Inquisition (post-review, contingent on Phase 5 not breaking the design)

- [ ] `cpp/bitlisp` per the language ADR, targeting the Core toolchain; differential CI against the Python reference (full corpus) and oracle wheels (intersection); libFuzzer on the validation layer with invariant oracles.
- [ ] Minimal Inquisition patch (new tapleaf version, validation hook, weight/cost mapping), no FFI layer.
- [ ] BIP-style draft for the tapleaf commitment + validator, extracted from `/spec`.
- [ ] Signet demo: the measured pool + offer puzzles live, exit-aggregation flow end-to-end.

---

## Working rhythm with Claude Code + Fable 5

- **Division of labor:** Fable 5 = architecture, spec prose, validation-rule design, divergence review, essay drafting. Claude Code = implementation, corpus and vector generation, harness plumbing, measurement tooling. Nothing crosses from design to code except through `/spec` (or `docs/lang/` for the tooling phase).
- **Session hygiene:** one unit per session; every session ends with vectors committed and CI green; sessions start from CLAUDE.md and the relevant spec section, not chat history.
- **Recurring checkpoint:** divergence-report review, invariant-failure triage, upstream release triage (adopt, take, decline), spec drift audit, plan re-sequencing when a done-criterion slips.
- **Risk watch-list, standing:** correlated blind spots (same author both sides of the diff harness; invariants now, external implementers post-Phase 5); witness numbers failing the gate (publish regardless); vocabulary scope creep before validation hardening; language scope creep delaying hostile review (the hard boundary and the Chialisp fallback); the witness-byte cost of computed-over-context claims (the Phase 4 measurement settles it); the identity and recombination classification (decision 12), the one part of the condition layer with no upstream fixed point, where hostile review is the test.
