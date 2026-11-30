# Language record

The decision record for the authoring language and its compiler,
the tooling layer `docs/lang/language.md` specifies. It is the
counterpart of the VM, condition, and commitment records for the
one layer that is not consensus: what was decided about the
language, on what evidence, and what would reopen it. Deviations
from Chialisp are listed in the language reference itself.

## 1. The standing criterion

The language is judged in this order (decision by Evan,
2026-11-29):

1. The size and auditability of the compiler. A reviewer should be
   able to read it whole.
2. The bytes of the programs it emits, because a program is
   revealed in the witness of every spend.
3. How easy the language is to write.

An easier language does not justify a compiler a reviewer cannot
hold in their head.

## 2. The 2026-11-29 study

**The question.** Rue, a typed language with Rust-like syntax that
targets CLVM, had become the Chia community's preferred authoring
language, and chia-gaming moved every puzzle to it on 2026-11-24
(its pull requests 610 to 617, which state costs and equivalence
and no reason for the move). Should BitLisp change languages?

**Compiler size**, counted on 2026-11-29 as code lines with tests,
comments, and blank lines excluded:

| compiler | code lines | dependencies |
| --- | --- | --- |
| BitLisp v0, `compiler.py` with its reader and keyword table | about 1,030 | none |
| Rue 0.13.1, the ten compiler crates | about 43,300 | 160 packages |
| Rue's linter, linked into the compiler | about 5,000 | |

Counting Rue's inline tests raises its figure to about 57,000. Rue
is pre-1.0, had seven releases in the six months before the study,
four of which changed compiled output, and its release notes
record optimizer miscompilations. One author wrote all but a dozen
of its commits. Its operator set, its BLS types, and Chia's cost
model are wired through the compiler, so a BitLisp back end would
be a fork, not a configuration.

**Program size.** Four programs were written in both languages
using only operators the two VMs share, compiled, and run on both
VMs, which agreed on every result. BitLisp figures use an open
parameter tail, because Rue emits no solution shape check.

| program | BitLisp v0 | v0, source hand-tuned | Rue |
| --- | --- | --- | --- |
| recursive list sum and length | 165 | | 131 |
| six guards, then three conditions | 263 | | 177 |
| the curried tree hash of `curry-hash.blib` | 423 | 237 | 181 |
| the vault's trigger path with its helpers | 965 | 779 | 633 |

Rue's output is 21 to 57 percent smaller than v0's, and 19 to 24
percent smaller than v0 source written with size in mind. The
hand-tuning is one change: a `defconstant` holding a 32-byte hash
inlines at every use, and computing the hash where it is used
costs at most 9 bytes against 35. The rest of the gap is Rue's call
convention and environment layout.

The guard program, for the difference in reading:

```
(program (KEY DEST AMT FEE HEIGHT LIMIT)
  (assert (= (strlen KEY) 32)
          (= (strlen DEST) 32)
          (> AMT 0)
          (not (> 0 FEE))
          (not (> (+ AMT FEE) LIMIT))
          (> HEIGHT 100)
    (list (list 50 KEY (sha256 DEST AMT))
          (list 51 DEST AMT)
          (list 82 HEIGHT))))
```

```
fn main(key: Bytes, dest: Bytes, amt: Int, fee: Int, height: Int, limit: Int) -> Any {
    assert key.length == 32;
    assert dest.length == 32;
    assert amt > 0;
    assert !(0 > fee);
    assert !(amt + fee > limit);
    assert height > 100;
    [[50, key, sha256(dest + amt as Bytes)], [51, dest, amt], [82, height]]
}
```

**The wider field.** Ten contract languages and toolchains were
measured beside Rue. Every maintained language with static types is 6,500
lines or more (CashScript the smallest, SimplicityHL about 26,000,
Arkade's compiler about 24,000). The only toolchains under 3,500
lines are Ivy (abandoned in 2020), the classic Chialisp compiler,
bllsh, and v0. A small typed language is not something anyone has
kept alive.

**What reviewers have objected to.** The public record of
objections to script proposals concerns consensus code, not
authoring tools. Miniscript was adopted with an unfamiliar
notation, and Bitcoin Core merged its analyzable layer while
leaving the policy compiler outside. Simplicity has the most
familiar surface of any candidate and the recorded objection is to
its implementation: "a sizable amount of code" and "uncomfortably
complex" beyond the core (Towns, delving 682, post 9). The study
found no proposal rejected over the size of its authoring
compiler, and none rejected for s-expressions.

**Thin additions to v0**, sized against the nearest measured
precedents and not built:

| addition | estimated lines | what it buys | what it costs |
| --- | --- | --- | --- |
| a second reader with infix and call syntax over the same forms | 350 to 550, and tests as large | familiar reading | two spellings of one language, with errors and the debugger still in s-expressions |
| optional type annotations checked by a separate pass | 450 to 800 | atom and list confusion caught | an annotation on solution data is an unchecked claim unless the checker tracks guards, which is where the large checkers get their size |
| a peephole pass over the emitted tree | 150 to 300 | under 1 percent on the vault and the singleton for the three simplest rules | the statement that what is written is what compiles |

## 3. Decisions

1. **The language stays v0 and the compiler stays ours.** RATIFIED
   (decision by Evan, 2026-11-29). Rue's compiler is about forty
   times the size of v0's with an optimizer that has shipped wrong
   code, which fails the first criterion whatever its output size.
   Unit 0's scratch-in-Python decision stands on fresh evidence.
2. **Smaller programs from the same small compiler.** Direction
   by Evan, 2026-11-29, each step decided on its own measurement.
   Size is pursued first where it costs no compiler: in how
   libraries and puzzles are written, and in how a puzzle is split
   across taproot leaves. Next come code generation choices that
   add no pass, the call convention and environment layout that
   make up the rest of the gap to Rue, taken only when measured on
   a benchmark puzzle and when the emitted shape stays something
   the language reference can state in a paragraph. A general
   optimizing pass stays out unless the trigger in section 4
   fires.
3. **The curry library computes its atom hashes at run time.**
   RATIFIED (decision by Evan, 2026-11-29). The hand-tuning above,
   applied to `puzzles/lib/curry-hash.blib`: 186 bytes off every
   program that includes it, for about 545 cost units per hash.
   Revisited when the weight mapping prices cost in bytes.
4. **The infix reader is deferred.** RATIFIED (decision by Evan,
   2026-11-29). It is separable and changes no semantics, so it is
   decided when the essay draft shows whether s-expressions cost
   readers.

## 4. What reopens this

- Unit 0's pre-registered trigger, unchanged: a vbyte threshold
  missed by compiled output, cleared by hand-optimization, and
  traced to optimization infrastructure and not to a fixable code
  generation choice.
- The typed v1 gate after Phase 5 review, where this study is the
  dated evidence on types.
- A deployment in which program bytes stop binding. A spend
  enforced by a co-signer reveals no program on chain, and there
  the second criterion falls away and the first and third decide.
