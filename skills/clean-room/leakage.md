# What crosses the barrier

The contract between the documenter, who writes the handoff, and the reviewer, who screens it.
Both read this file whole. In port mode only the last section applies.

The line comes from the law the practice grew up under, not from taste. Copyright protects
expression: the code, its comments, its structure and its documentation prose. It does not
protect behaviour, ideas, functionality, programming languages or data formats (SAS v World
Programming, CJEU 2012). US courts accepted a clean room as evidence of independent creation
once the spec carried only function and the implementer never saw the code (NEC v Intel,
1989). The same case found the early, unscreened versions infringing. Everything below
follows from those two sentences.

## May cross

- **Behaviour.** What happens, observably, for each class of input: outputs, side effects,
  errors, ordering, limits. Written as requirements someone could check by running the thing.
- **The public interface, as far as interoperability needs it.** Entry point names callers use,
  their parameters, types and return shapes; error types callers catch; configuration keys.
  Names are the compatibility contract when existing callers must keep working, and nothing
  more. A name no caller can reach is internal, and internal names never cross.
- **Formats.** Wire protocols, file formats, byte layouts, encodings, as data shapes or schemas.
- **Facts.** Constants a standard or an external format fixes: a magic number in a file header, a
  code point range, an RFC's status code. Cite the standard, not the source file.
- **Examples.** Input and expected output pairs the documenter produced by running the original
  on inputs it wrote itself.
- **Bounds.** Performance, memory and size limits, measured on the original and stated as
  numbers.
- **Questions from the clean side**, in full. Only answers are screened.

## Never crosses

| Kind | Looks like | Why it is a leak |
| --- | --- | --- |
| Code | a snippet, a line, a regex copied out, a SQL statement | expression, verbatim |
| Pseudocode shaped like the source | "loop over the probers, keep the best confidence, fall back to the default" when that is how the original is written | structure, sequence and organisation are protected, and they are the part a token-level similarity tool misses |
| Internal names | a private function, class, variable, module or file name, even in prose | each one is a fingerprint, and it steers the implementer toward the same decomposition |
| Decomposition | "the parser has three stages", a module list, a class hierarchy, a call graph | layout is structure |
| Comments and docs prose | a sentence from a docstring, a README, a man page, an error message's wording beyond what callers match on | the documentation is protected too; the SAS case lost on its manual |
| Tables and data | the original's lookup tables, weight tables, word lists, test vectors, test files | a table someone compiled is expression unless a standard fixes it; the chardet rewrite reused its original's test data and was criticised for exactly that |
| Algorithms described step by step | a sequence of internal steps that is the original's, not the only way | describe what the result must be, not how the original gets there. Name a published algorithm by its published name when the result depends on it, and cite the paper |
| Pointers back | a path, URL, commit, line number, "see the original's X" | an instruction to go and read the source defeats the barrier; the chardet plan told the agent to fetch the original file "as the authoritative reference" |
| Quirks without a reason | reproducing an odd behaviour with no caller that depends on it | either a caller depends on it (then it is behaviour, stated as such) or it is the original's accident (then it goes in Rejected options) |

## The judgement calls

**Error messages.** The type and the code cross when callers match on them. The wording
crosses only when callers match on the text; otherwise the spec says what the message must
convey, and the implementer words it.

**A public name that is also the internal structure.** A public method list that mirrors the
internal design is still public; it crosses as the interface. Its docstrings do not.

**Ordering that looks internal.** If output order is observable (a list returned, a log
written), it is behaviour. State the order as a rule ("sorted by confidence, ties by name"), not
as the order the original happens to compute things in.

**One way to do it.** When the behaviour admits one implementation (a checksum, a format), the
resemblance comes from the function, and NEC v Intel accepted similarity forced by
compatibility. Say so in the spec beside the requirement, so the reviewer and a later reader
see it was forced, not copied.

**Numbers.** A threshold the original tuned (a confidence cutoff, a buffer size) is behaviour
when callers can observe it: state the observable effect and the value. Where they cannot,
state the bound the behaviour must meet and let the implementer choose the number.

## The reviewer's scan

Before the review, the orchestrator writes two files per round: identifiers of six or more
characters shared by the source and the handoff, and eight-word runs shared by them. Every
entry gets a ruling from the reviewer.

- Shared identifier: `interface` (a public name that crosses), `word` (an ordinary word or
  domain term), or `leak`.
- Shared eight-word run: `forced` (the only natural way to say it, or a standard's wording,
  cited), or `leak`. Expect almost every one to be a leak.

## Port mode

Nothing is forbidden: the licence travels with the code, and the port may read and even
translate the original. What the screen checks instead is that the spec is complete enough to
build from without re-deriving intent from the source: every public behaviour, every failure
case, every row of `semantics.md` decided, and the licence and notices carried. The original's
tests and data may be ported with it.
