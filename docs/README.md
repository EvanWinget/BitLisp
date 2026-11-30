# docs

- [motivation.md](motivation.md): why the project exists, the
  capability argument against Script, and how Simplicity, bllsh, and
  BitLisp relate.
- [execution-plan.md](execution-plan.md): the phased working plan.
- [plan-history.md](plan-history.md): the full text of plan entries
  that have landed, with the dated decisions each records.
- [bitcoin-script-successor-evaluation.md](bitcoin-script-successor-evaluation.md):
  the factual comparison this repo executes against. The section 5
  design obligations are citable from spec and CLAUDE.md.
- [vm-record.md](vm-record.md): the VM record behind spec/VM.md, the
  divergence table, the oracle provenance, and the design decision
  record. Cited by CLAUDE.md ground rule 3.
- [condition-record.md](condition-record.md): the Phase 2 counterpart
  behind spec/CONDITIONS.md and spec/VALIDATION.md, the
  divergence-from-Chia table, reference provenance, decision record,
  and the novel-layer register. Cited by CLAUDE.md ground rule 3.
- [commitment-record.md](commitment-record.md): the record behind
  spec/SPEC.md, the leaf version and commitment scheme, its
  reference provenance, the measurements it rests on, and the
  decision record.
- [opcode-comparison.md](opcode-comparison.md): informative side-by-side
  of the CLVM, bllsh, and BitLisp operator sets.
- [objection-register.md](objection-register.md): every objection on
  the public record to a Lisp VM for Bitcoin or to the conditions
  architecture, with BitLisp's answer, its status, and where it
  lives. The skeleton of the Phase 5 essay.
- [mutation-triage.md](mutation-triage.md): what the mutation
  harness found when run against the vector corpus, the survivor
  classes accepted and why, and the vectors each pass added.
- [condition-comparison.md](condition-comparison.md): informative
  side-by-side of Chia's deployed condition vocabulary and BitLisp's
  v0 vocabulary, plus the validation-layer architecture comparison.
- [glossary.md](glossary.md): Bitcoin terms beside the Chia terms
  they correspond to.
- [puzzles/vault.md](puzzles/vault.md) and
  [puzzles/singleton.md](puzzles/singleton.md): the two benchmark
  puzzles written so far, their designs and measurements.
- [lang/syntax.md](lang/syntax.md): the text s-expression syntax
  read and written by the Phase 3 front end, with the printer normal
  form and the round-trip guarantee.
- [lang/language.md](lang/language.md): the v0 authoring language,
  the program form, its declarations and special forms, the
  compiled environment shape, and the symbol table format.
- [lang/repl.md](lang/repl.md): the bitlisp REPL, its debugger, and
  the one-shot converter and compiler commands beside it.
- [lang/curry.md](lang/curry.md): currying and program identity,
  the curried shape, the uncurry contract, the tree hash as the
  program's name, and the command surfaces over them.
- Essay drafts land here in Phase 5.
