# Formal Specification and Correctness Proofs for pythonplon

This document specifies the operational semantics and safety invariants of the Python subset implemented by pythonplon, states invariants **I1–I9**, proves them on paper with reference to the implementation in `src/domain/` and `src/application/`, and records where the implementation falls short.

**Verification status.** There is **no Lean, Coq, Isabelle, TLA+ or other machine-checked proof** in this repository (`docs/formal/` contained only this document). All proofs below are rigorous mathematical arguments on paper (induction / structural induction / case analysis). **Mechanized verification** here means only executable tests: Blood unit tests (`lexer_tests.blood`, `parser_tests.blood`) and deterministic differential conformance tests against **CPython 3.9.6** via `tests/tools/oracle.py`. Labels used throughout: **[Paper]** (proved here), **[Differential]** (executable comparison against CPython 3.9.6), **[Unit]** (Blood `test "..."` blocks).

**Contents.** [1. Scope and assumptions](#1-scope-and-modeling-assumptions) · [2. Notation and models](#2-notation-and-models) · [3. Core invariants I1–I9 and proofs](#3-core-invariants-and-proofs) (incl. [3.10 audit findings](#310-audit-findings-real-deviationsbugs-observed-not-fixed-here)) · [4. Proof sketches and verification map](#4-proof-sketches-and-verification-map) · [5. Differential conformance evidence](#5-differential-conformance-evidence) · [6. Known gaps and future work](#6-known-gaps-and-future-work) · [Appendix A](#appendix-a-implementation-evidence-map)

---

## 1. Scope and Modeling Assumptions

### 1.1 Modeled fragment

We model the pipeline of `interpreter.run_source` (`src/application/interpreter.blood:12`):

```
source str ──lex──▶ LexOut{tokens, strings, byte_pools} ──parse_source──▶ Program (arena AST)
           ──vm_init──▶ Vm ──exec_program──▶ Flow | PyErr ──▶ Outcome{out, err_out, exit_code}
```

The modeled subset is: lexer indentation (`INDENT`/`DEDENT`), line joining, comments, numeric/string/bytes/f-string literals and escapes (`lexer.blood`, `token.blood`); arena AST and recursive-descent parser for statements and Pratt-style expressions including chained comparisons, comprehensions, lambdas, walrus, slices, f-strings, `yield` syntax (`ast.blood`, `parser.blood`); `Copy` tagged `Value` addressing typed arenas on `Vm` for `None`, bool, `i64`, `BigInt`, `f64`, UTF-8 `str`, bytes, bytearray, list, tuple, dict, set, frozenset, range, slice, functions, builtins, classes, instances, bound methods, iterators, modules, super (`value.blood`, `vm.blood`); deterministic tree-walking evaluation with `Flow` and `fails { PyErr }` (`eval.blood`, `call.blood`); builtins/methods/modules `math` and `sys` (`builtins.blood`, `methods*.blood`, `bytes_methods.blood`, `ops.blood`, `format.blood`, `attr.blood`, `iter.blood`, `modules.blood`).

### 1.2 Out of scope

* **Generators/coroutines**: `yield`/`yield from` parse but evaluation raises `RuntimeError: generators are not supported yet` (`eval.blood:1162`); `send`/`throw`/`close` absent; generator expressions are evaluated eagerly into a sequence iterator (`eval.blood:1148-1153`); `async`/`await` unsupported (`parser.blood:101-102`, `eval.blood:1163`).
* **`contextlib`**: `with` / `__enter__` / `__exit__` are implemented (`eval.blood:exec_with`), but `modules.blood:import_module` only provides `math` and `sys`; no `contextlib` module.
* **Complex numbers**: no complex type; negative-base fractional float power returns `NaN` (`ops.blood:1112-1118`).
* **Full CPython C-API/stdlib**: no extension modules, buffer protocol, refcounts, frames/tracebacks beyond `PyErr.line`.
* **Unicode beyond implemented ranges**: ASCII-only case mapping and heuristic character classes (`methods_str.blood:10-53`); only UTF-8/ASCII/Latin-1 codecs; no normalization.
* **BigInt performance**: schoolbook multiplication (`bigint.blood:big_mul`), repeated short division for decimal conversion.
* **GC / memory reclamation**: arenas are append-only; slots are never freed and there is no cycle collector.
* **Resource exhaustion/timing**: unbounded user loops, memory exhaustion, big-int cost not modeled. Explicit guards: recursion depth 900 (`vm.max_depth`), big-int left shift count cap 1,000,000.

### 1.3 Trust boundary and assumptions

* Python source is untrusted. We assume source is **valid UTF-8** (a Blood `str`); malformed UTF-8 is outside I2.
* Python code cannot forge a `Value` or arena index: all indices come from constructors in `vm.blood`/`eval.blood`/`call.blood`/`builtins.blood`.
* `src/domain/` performs no I/O; output is captured in `vm.out`/`vm.err_out`; exit codes and stderr formatting live in `interpreter.blood`/adapters. Blood `mut` parameters are in/out references; `?` propagates `fails { PyErr }`; `try/catch` intercepts.
* Machine model: 64-bit two's-complement `i64`, IEEE-754 `f64`. **Blood traps on i64 overflow outside `@overflow(wrap)` functions** (observed `blood trap: integer_overflow`, exit 101); core arithmetic in `ops.blood` avoids traps via wrapping/checked helpers, but some library paths do not (listed in §3.10 and §6). All no-panic claims are conditional on that list.
* The oracle is deterministic example checking, not proof.

---

## 2. Notation and Models

### 2.1 Judgements

* `lex(s) ⇓ T | err` — tokenizer yields `LexOut` or a line-numbered `PyErr` (`SyntaxError`/`IndentationError`); `parse(s,f) ⇓ P | err` — `Program` AST or `PyErr`.
* `P ⊢ e ⇓ v | err` — expression evaluation in the current `(Vm, env)` (`v : Value`; `err : PyErr`); `P ⊢ s ⇓ f | err` and `P ⊢ b ⇓ f | err` for statements/blocks, where `f ∈ Flow`. `call_value(callee, v*, kw*) ⇓ v | err` for calls.
* Failure is absorbing under `?`; only `exec_try`, `exec_with`, `getattr`/`hasattr` defaults, and iterator `StopIteration`/`IndexError` handling convert/catch failures.

### 2.2 Flow

`Flow ::= Normal | Break | Continue | Return(v)` (`eval.blood:8-13`). `exec_block` (`eval.blood:17-26`) returns the first non-`Normal` flow or `Normal` at block end. Loops consume `Break`/`Continue`, functions consume `Return` (`call.blood:169-180`), class bodies reject non-`Normal` flow (`eval.blood:395-397`).

### 2.3 Environment Γ

A frame is `EnvObj {vars: Vec<(u32, Value)>, parent: u32, kind: Module|Function|Class, globals_decl, nonlocals_decl, is_comp}` (`vm.blood:15-22`), stored in `Vm.envs`. `Γ(i)` maps frame ids to frames; `π(i)` is `parent`; `vars(i)`, `G(i)`, `N(i)` are its bindings and declaration symbol lists. Frame `0` is the module frame created in `vm_init` (`vm.blood:206-214`) with `π(0) = NO_ENV` (`NO_ENV = u32::MAX`); `new_comp_env` creates `Function` frames with `is_comp = true` (`vm.blood:615`). Resolution `env_get` is `vm.blood:653-668`; assignment `env_set` is `679-695` (formalized in I6).

### 2.4 Heap H and well-formedness

`Vm` (`vm.blood:111-145`) = typed arenas `H = (strings, bytes_objs, lists, tuples, dicts, sets, funcs, bigs, classes, instances, bounds, iters, modules, slices, ranges, seq_pool, zip_pool, supers)` plus `envs`, output buffers, `depth/max_depth`, `exc_stack`, `cur_env/cur_func/cur_owner`, `builtin_vars`, `argv`. Arena allocation is **fresh append**: a constructor sets `id = |A|` and pushes, so `A' = A ++ [obj]` and `id < |A'|`; slots are never removed (collection clears truncate the inner `Vec` only). `WF_H(v)` means every index carried by `v` is in bounds of its arena (`Str`, `Bytes`, `List`, `Tuple`, `Dict`, `Set`, `Func`, `Class`, `Instance`, `Bound`, `Iter`, `Module`, `Slice`, `Range`, `Super`) and `Big(id)` points to a canonical `BigInt` (Definition 2.5); `WF_H(P)` means all arena ids referenced by the AST are in bounds.

### 2.5 Canonical BigInt

`BigInt {neg: bool, limbs: Vec<u32>}` (`bigint.blood:6-9`) is sign-magnitude little-endian base `2^32`: `⟦b⟧ = (-1)^(b.neg) · Σ_{i<|limbs|} limbs[i]·2^(32i)`.

**Definition 2.5 (Canonical form `Canon`).** `Canon(b)` iff (i) `|limbs| = 0 ⇒ ¬b.neg`, and (ii) `|limbs| > 0 ⇒ limbs[|limbs|-1] ≠ 0`. Lemma: `⟦·⟧` is a bijection between canonical `BigInt`s and `ℤ`; zero is uniquely `limbs = []`, `neg = false`.

### 2.6 Well-formed state

`WF(S)` holds iff: `0 < |Γ|`, `π(0)=NO_ENV`; every `π(i)` is `NO_ENV` or a valid frame id and repeated parent steps reach `0` (no cycles); every stored `Value` satisfies `WF_H` except `.Unbound` which may occur only in function-frame variable slots (I6); every `FuncObj.closure_env`, class base (acyclic, created earlier), instance class, `BoundObj` payload, and `IterObj` arena reference is valid; `depth ≤ max_depth`.

---

## 3. Core Invariants and Proofs

### I1 — Lexer progress and token-stream well-formedness

**Theorem I1.** For every valid-UTF-8 source `s`, `lex(s)` terminates in ≤ `|s| + 1` iterations of `run` (`lexer.blood:658`) and returns either `LexOut` or a line-numbered `PyErr`. On success the stream ends with exactly one `.Eof`, `paren_depth = 0`, indentation stack is `[0]`, `#INDENT = #DEDENT`, and nesting is balanced. Unmatched brackets, mismatched dedents, unterminated strings, bad numbers, or invalid characters fail with a `PyErr` and no token stream.

**Proof. [Paper].** *Progress:* `pos` starts at 0. Each `run` iteration either calls `handle_indent` (`lexer.blood:589-656`) when `at_line_start ∧ paren_depth = 0` or enters the token dispatch. `handle_indent` computes whitespace width to `p ≥ pos`: if the line is blank/comment/EOF (`nxt ∈ {\n,\r,#,0}`), it consumes through the newline or EOF (`q`): for `#` it advances at least past `#`, for newline past 1–2 bytes, for whitespace-to-EOF `p > pos` (unless `pos ≥ |s|`, checked before the loop), so `st.pos = q > pos` and `at_line_start` stays true; otherwise `st.pos = p ≥ pos`, `at_line_start = false`, and the next byte is a token start (no whitespace/comment/newline). In dispatch, horizontal whitespace skip advances or falls through; `#` comment advances ≥1; newline 1–2; backslash continuation 2–3; `scan_number` (`192`) consumes ≥1 digit or `.`; identifier/prefix (`scan_word_end`, `289`) consumes ≥1 since called on an ident start; string consumes ≥1 quote (`429`); `scan_operator` advances by `width ≥ 1` (`583`); or the loop breaks when `pos ≥ |s|`. Thus `pos` strictly increases every non-exiting iteration and is bounded by `|s|`. *Balance:* `indents` starts `[0]` (`lex`, `778`). `handle_indent` pushes one level and emits `INDENT` exactly when `width > top` (`636-638`), and pops while `top > width`, emitting one `DEDENT` per pop (`639-647`); success requires the resulting top equals `width`, else it fails with `IndentationError`. At EOF every remaining level above `[0]` is popped emitting `DEDENT` (`759-765`), then `Eof` is emitted once (`766`). Hence pushes = pops, stack never below 1, final stack `[0]`, `#INDENT = #DEDENT`. `paren_depth` increments on `(`/`[`/`{`, decrements on closers and fails if already 0 (`555-575`); EOF with depth > 0 fails (`756-758`). Every `fail` uses `syntax`/`indentation` with a line (`st.line` or a saved line, e.g. `scan_string` opening line). ∎

*Caveats:* `col` is byte-based; columns reset to indentation width. **Verification:** `[Unit]` 13 tests in `lexer_tests.blood` (indent/dedent, blank/comments, maximal munch, joins, numbers, big flag, escapes, triple quotes, keywords, semicolons, tabs); `[Differential]` all 35 corpus files parse.

### I2 — String literal decoding correctness

**Theorem I2 (non-f-string literals).** Under valid UTF-8 source, `scan_string` (`lexer.blood:429`), `append_plain` (`392`) and `scan_escape` (`304`) produce CPython 3.9 bytes for the implemented forms: (1) UTF-8 scalar boundaries are preserved (each non-ASCII scalar copied as its complete byte sequence, scanner advancing by scalar width); (2) escapes `\\ \' \" \a \b \f \n \r \t \v`, `\xHH`, `\uHHHH`, `\UHHHHHHHH`, backslash-newline (incl. `\r\n`), octal `\ooo` decode as Python, truncated hex fails, unknown escapes keep backslash+char, trailing backslash fails; (3) raw strings never process escapes (backslash+following byte(s) copied literally, odd trailing backslash makes the literal unterminated); (4) bytes literals reject source bytes ≥128 and escapes >255; str escapes reject code points > `0x10FFFF`.

**Proof. [Paper].** *Plain runs:* bytes mode loops over `n` bytes and rejects `c ≥ 128` (`400-409`). Str mode (`412-425`) walks `pos` from `at` to `end`; width `w = 1` for ASCII, `2` for `0xC0..0xDF`, `3` for `0xE0..0xEF`, `4` for `0xF0..0xF7`, else 1. In valid UTF-8 leading bytes are never continuation bytes (`0x80..0xBF`), so `src[pos..stop]` is exactly one scalar and `out.push(piece)` copies its bytes unchanged; induction on scalars preserves boundaries. `scan_string` calls `append_plain` with `n=1` for ordinary chars (`480`); a non-ASCII scalar widens `stop` past 1 and `adv(st, pos-at)` consumes the whole scalar (`425`). Raw backslash pairs with a multibyte scalar following still consume the whole scalar on the next loop iteration. *Escapes:* `scan_escape` advances past `\`, maps the eleven simple escapes (`308-329`), handles backslash-newline consuming `\n`/`\r`/`\r\n` and incrementing line (`330-335`), reads exactly 2/4/8 hex digits for `x/u/U` failing on bad/truncated digits, enforces bytes ≤255 and str ≤`0x10FFFF` (`336-355`), reads 1–3 octal digits (`357-374`), rejects `c=0` as unterminated, and preserves unknown escapes literally (`376-387`). Each branch advances and appends at most the represented scalar. *Raw:* in `raw || is_fstr` (`467-475`) backslash never calls `scan_escape`; it copies `\` plus next byte (2, or 3 for `\r\n`) via `append_plain`, updating line on embedded newline; a backslash before the quote consumes the quote as content, so odd trailing backslashes run to EOF and fail unterminated. *Terminators:* single vs triple quote handled at `436`; non-triple raw newline fails, triple accepts newlines; closing quote pushed to `strings` (`.Str`) or `outb` to `byte_pools` (`.Bytes`). *Caveats:* str mode accepts surrogate `0xD800..0xDFFF` and octal >255 (as Python 3.9 does); **f-string literal text violates (1)** (below). `parse_string_literal` (`parser.blood:1269`) joins adjacent literals, rejects mixing bytes/nonbytes, delegates f-strings to `parse_fstring_parts` (`1403`); the lexer leaves f-string bodies raw, and `decode_fstr_literal` (`1333`) uses `out.push_scalar(c.to_u32())` per byte (and `lit_run` likewise at `1533`), re-encoding each UTF-8 byte as a separate code point, uses `hex_digit_small` (invalid hex → 0), and does not reject `> 0x10FFFF`; nested format specs are explicitly rejected (`1479`). Expression text is re-lexed/parsed by fresh `lex(expr_src)`/`Parser`, so literals inside `{...}` use correct decoding. ∎ (modulo f-strings)

**Verification:** `[Unit]` strings/triple-quote tests; `[Differential]` `t1_strings` (76), `t2_string_methods` (96), `t2_string_format` (83); defect #2 in §3.10.

### I3 — Parser: precedence, well-formed AST, line-numbered errors

**Theorem I3.** For every token stream produced by `lex`, `parse_source` (`parser.blood:58`) satisfies: (1) grouping equals the Python 3.9 grammar for implemented expressions (Table 3.1), including `-2 ** 2 = -(2 ** 2)`, `2 ** -2 = 2 ** (-2)`, right-assoc `**`, left-assoc arithmetic/bitwise, right-recursive unary/`not`, left-assoc `and`/`or`, comparison chaining in one `Compare` node, lambda lowest; (2) every successful parse yields well-formed arena indices, with `NO_ID = u32::MAX` only as a guarded absent sentinel and blocks contiguous in `Program.blocks`; (3) every failure is a `PyErr` (`SyntaxError`/`IndentationError`) with `line > 0`.

**Table 3.1 — precedence low → high (`parser.blood`).**

| Level | Production | Functions | Assoc. |
|---|---|---|---|
| 1 | `lambda`, walrus `NAME := test` | `parse_test` 678, `parse_lambda` 704 | right body |
| 2 | `a if c else b` | `parse_test` 678 | right |
| 3 / 4 | `or` / `and` | `parse_or` 713 / `parse_and` 724 | left |
| 5 | `not` | `parse_not` 735 | right prefix |
| 6 | comparisons `== != < <= > >= in, not in, is, is not` | `parse_comparison` 745 | chain |
| 7–10 | `\|`, `^`, `&`, `<< >>` | `parse_bitor` 778, `parse_bitxor` 789, `parse_bitand` 800, `parse_shift` 811 | left |
| 11 / 12 | `+ -` / `* / // % @` | `parse_arith` 832 / `parse_term` 853 | left |
| 13 | unary `+ - ~` | `parse_factor` 876 | right recursive |
| 14 | `**` | `parse_power` 888 | right (exp = `parse_factor`) |
| 15 | call/subscript/attr | `parse_atom_expr` 983 | left postfix |
| 16 | atoms, displays, comprehensions, yield, await | `parse_atom` 1027, `parse_brace_display` 1160 | — |

**Proof. [Paper].** *Precedence:* each parser calls the next-tighter operand parser and loops (or recurses) at its own level. `parse_term → parse_factor`: prefix unary recurses on `parse_factor`, whose `parse_power` consumes `**` outside the unary, giving `-2 ** 2 = -(2 ** 2)`; `parse_power` parses exponent with `parse_factor`, allowing `2 ** -2` and right-associating via recursive `parse_power`. Loops in arithmetic/bitwise/shift/boolean parsers build left-nested nodes. `parse_test` checks `KwLambda` and `NAME :=` before `parse_or`, and after `parse_or` checks `KwIf` with `cond = parse_or`, `orelse = parse_test`, so conditional is right-assoc and lambda/walrus are lowest. `parse_comparison` uses two-token lookahead for `not in`/`is not` (`760-766`), parsing each comparator once and storing `ops`/`comparators` vectors. `parse_atom_expr` loops on `(`, `[`, `.` for postfix. *Well-formedness:* `ast.blood` allocators `add_expr` (238), `add_stmt` (244), `add_const` (232), `pool_str` (216), `pool_bytes` (226), `symbol_id` (205), `make_block` (250) each return `old_len` before pushing; by induction on parsing, every stored id was allocated earlier and is `< final_len`. `make_block` returns contiguous `{start, len}`; `Program.body` is the top-level block (`parse_module`, 78-89). Optional references use `NO_ID` and are checked before indexing in eval (Return/Raise/Assert/AnnAssign/Slice/`**` dict entries/Param.default/With.target/ExceptHandler.typ/ImportAlias.asname). Token/pool reads use bounds-safe `tok_text`/`get_cloned(...) ?? default`. *Progress/errors:* `parse_module` consumes `Newline` or a statement (each consuming ≥1 token or failing); `parse_suite_body` consumes `Newline` + `Indent`, statements to `Dedent`/`Eof`, and one `Dedent`; I1's balance pairs every `Indent` with a `Dedent` in the same suite, so no stray `Dedent` reaches module level. Errors use `fail syntax(msg, line)` with token/caller line >0; lexer errors already carry line. ∎

*Caveats:* f-string expressions are lexed/parsed from extracted `expr_src` (`parser.blood:1515-1517`) and errors report relative lines (e.g. line 1 instead of enclosing line 2; still >0; §3.10 #18). `parse_params` ignores `/` (keyword binding still allowed for `Pos`); annotations parsed and discarded; decorators stored source-order and applied reversed; `async` rejected explicitly (`102`); `parse_yield` builds Yield nodes, rejection occurs in eval.

**Verification:** `[Unit]` 15 `parser_tests.blood` tests (including `-2 ** 2`, precedence, error line); `[Differential]` all 35 files parse.

### I4 — BigInt canonical form, conversion round-trip, total order, floor division

**Theorem I4.1.** If `Canon(a)`, `Canon(b)`, then every constructor/normalizer result below is canonical, and every `BigInt` stored in `Vm.bigs` is canonical: `big_zero`, `big_one`, `big_norm`, `big_from_u64`, `big_from_i64`, `big_from_str`, `big_mul_small`, `big_add_small`, `big_neg`, `big_add_abs`, `big_sub_abs`, `big_add`, `big_sub`, `big_mul`, `big_shl_abs`, `big_shr_abs`, `big_shr`, `big_divmod_abs`, `big_divmod`, `big_pow`, `big_bitop`.

**Proof. [Paper]** (constructor case analysis in `bigint.blood`). `big_zero` (11): `[]`, `neg=false`. `big_one` (15): `[1]`. `big_norm` (20): trims trailing zero limbs to `mut_len`, copies exactly `0..mut_len`, forces `neg=false` when empty; non-empty last limb is nonzero by maximality. `big_from_u64` (30): pushes low if `mag≠0`, high if nonzero, forces `neg=false` if empty. `big_from_i64` (40): zero → zero; else exact wrapping magnitude (`0u64.wrapping_sub` works for `MIN`) → `big_from_u64`; `MIN` gives `[0,0x80000000]`, neg. `big_mul_small` (66): zero cases; `cur = limb*m + carry ≤ (2^32-1)^2 + (2^32-1) < 2^64`; final limb nonzero (if top*m+carry low word is 0, carry appended nonzero). `big_add_small` (79): carries then `big_norm`. `big_from_str` (50): accumulates decimal digits via mul/add_small, final `big_norm` (decimal only — see #3). `big_neg` (180): zero→zero, else flips sign. `big_add_abs` (142): `n = max` limbs, carry; top is nonzero unless low word 0 with carry 1 appended; returns `neg=false`. `big_sub_abs` (158): normalized magnitude. `big_add` (185): same sign → add_abs+norm; opposite → compare magnitudes, zero if equal else sub_abs on larger with its sign. `big_sub` (202): add with neg. `big_mul` (206): schoolbook; max word sum `(2^32-1)+(2^32-1)^2+(2^32-1)=2^64-1` fits `u64`; final `big_norm` with `a.neg ≠ b.neg`. `big_shl_abs` (231): zero/n=0 clone; inserts `word_shift` zero limbs and shifts; top nonzero unless shifted high bits set carry (then appended). `big_shr_abs` (251): zero/empty cases; shifts down and `big_norm`. `big_shr` (286): `mag = shr_abs(|a|)`; positive returns mag; negative adds 1 iff `big_any_bits_below` (discarded low bits nonzero) then `big_neg`, else `big_neg(mag)`. `big_divmod_abs` (298): binary long division; `q` via `big_set_bit` (clones canonical, ORs bit, zeros only up to limb, top limb nonzero), `r` via canonical shl/add/sub_abs; both normalized positive. `big_divmod` (321): sign wraps normalized with zero→neg=false, adjustment via `big_sub`/`big_add`. `big_pow` (336): repeated `big_mul` from `big_one`. `big_bitop` (392): `big_to_twos` produces raw vectors; `big_from_twos` (373) normalizes nonnegative, and for negative top word complements+adds 1 then `big_norm` magnitude with `neg = !is_zero`. `big_to_value` (429) calls `big_norm` before fitting/storing. ∎

**Theorem I4.2 (i64 round-trip).** For all `x : i64`: `big_fits_i64(big_from_i64(x)) = Some(x)` and `big_to_value(big_from_i64(x)) = .Int(x)`. For canonical `b`, `big_fits_i64(b) = Some(⟦b⟧)` iff `⟦b⟧ ∈ [-2^63, 2^63-1]`, else `None`.

**Proof. [Paper].** `big_from_i64` stores magnitude in ≤2 little-endian limbs; `big_fits_i64` (`409-426`) returns `Some(0)` for empty; reconstructs `mag = limbs[0] | (limbs[1] << 32)` for ≤2 limbs. Nonnegative: `Some(mag)` iff `mag ≤ 2^63-1`; negative: `Some(i64::MIN)` for `mag = 2^63`, `Some(-mag)` for `< 2^63`, `None` above; >2 limbs ⇒ magnitude ≥ 2^64 ⇒ `None` (correct because canonical has no leading zeros). `big_to_value` normalizes then returns `.Int(x)` on `Some`. ∎

**Theorem I4.3.** On canonical BigInts, `big_cmp` (`133-140`) is a total order compatible with `⟦·⟧`; `big_cmp(a,b)=0 ⇔ ⟦a⟧=⟦b⟧`.

**Proof. [Paper].** `big_cmp_abs` (`118-131`) compares limb counts (canonical ⇒ larger count = larger magnitude) then limbs from most to least significant, which is lexicographic order on magnitude. `big_cmp` handles zero-zero = 0, different signs (negative smaller), same sign multiplies by sign. Sign-magnitude total order; uniqueness of canonical form gives equality iff 0. ∎

**Theorem I4.4 (floor divmod).** For canonical `a,b` with `b ≠ 0`, `(q,r) = big_divmod(a,b)` satisfies `a = q·b + r`; `b > 0 ⇒ 0 ≤ r < b`; `b < 0 ⇒ b < r ≤ 0` (i.e. `sign(r)=sign(b)` and `|r|<|b|`). Precondition `b ≠ 0` (callers check zero first).

**Proof. [Paper].** Let `A=|a|, B=|b|>0`. `big_divmod_abs(A,B)` gives `A = q0·B + r0`, `0 ≤ r0 < B`: the loop scans bits of `A` from MSB to LSB; invariant: `r` is prefix mod `B` and low bits of `q` are quotient bits; update `(2r+bit)` and subtract `B`/set bit when `≥ B` preserves `prefix = q_prefix·B + r`; since `r < B`, `2r+1 < 2B`, one subtraction restores `r < B`. Let `q_s = a.neg ≠ b.neg`, `r_s = a.neg`; `q_t = (-1)^{q_s} q0`, `r_t = (-1)^{r_s} r0`. Then `q_t·b + r_t = (-1)^{a.neg}(q0 B + r0) = a` because `q_s ⊕ b.neg = a.neg`. Cases: (1) `r0 = 0`: `q = q_t, r = 0`, identity and range hold. (2) `r0 > 0 ∧ ¬q_s`: `a.neg = b.neg`, so `r = r_t = sign(b)·r0` has sign of `b` and `0 < r0 < B`; identity holds with `q = q_t`. (3) `r0 > 0 ∧ q_s`: `a.neg ≠ b.neg`, code does `q = q_t - 1`, `r = r_t + b`; then `q b + r = q_t b + r_t = a`. Writing `ε = sign(b)`, `r_t = -ε r0`, `b = εB`, so `r = ε(B - r0)` with `0 < B - r0 < B`; sign and bound match `b`. ∎

**Verification:** `[Differential]` `t1_int_arithmetic` 63 checks (all floor/mod sign combinations, big add/sub/mul/div/mod/pow, shifts, bitwise, `pow(...,1000)`), `t3_math_module` 118; no randomized property tests and no `bigint_tests.blood`.

### I5 — Numeric semantics: promotion, floor div/mod, no traps in core arithmetic

**Theorem I5.1 (exact promotion).** For all `x,y : i64` and defined Python operations, `int_bin` (`ops.blood:992-1037`) returns `.Int(exact)` when the exact result fits `i64`, else a canonical `.Big` equal to the exact result; no wrapping in `int_bin` itself.

**Proof. [Paper].** `add_checked` (`124-127`) and `sub_checked` (`129-132`) return `None` on the standard two's-complement sign criterion `((s^a)&(s^b))<0`; `mul_checked` (`134-144`) handles zero and `±1` (including `MIN·-1 → None`), else `p = a.wrapping_mul(b)` and returns `Some(p)` iff `p/b == a`. On `None`, `big_bin_i64 → big_bin` converts via `as_big → big_from_i64` (exact, I4.2), computes exact `big_add/sub/mul`, and `big_to_value` normalizes to exact `.Int`/`.Big`. `pow_int` (`1049-1089`): `exp<0` handles base 0 (ZeroDivisionError), base ±1, `exp=MIN` OverflowError, else `1.0 / big_to_f64(big_pow(base, -exp))`; `exp≥0` does exponentiation by squaring with `mul_checked`; invariant `r·b^e = base^exp`; on overflow recomputes exact `big_pow(big_from_i64(base), exp)` → `big_to_value`. `LShift`: negative count `ValueError`; `y≥64` zero→0 else big; `y<64` `r = wrap_shl`, overflow iff `x≠0 ∧ (r >> y) ≠ x` using arithmetic shift (e.g. `1<<63 = MIN`, `MIN>>63 = -1 ≠ 1`; `-3<<62 = 2^62`, `>>62 = 1 ≠ -3`), then big path. `RShift`: negative count `ValueError`; `y≥64` → `-1` if `x<0` else `0`; else arithmetic `x >> y`. `FloorDiv/Mod`: zero divisor fails; `MIN / -1` FloorDiv → big, Mod → 0; else `q = wrap_div` (trunc toward 0), `r = wrap_rem`; if `r≠0 ∧ sign(r)≠sign(y)`: FloorDiv returns `q-1`, Mod returns `r+y`. Identity `x = qy+r`; new remainder sign of `y`, magnitude `|y|-|r| ∈ (0,|y|)`; `q-1` and `r+y` cannot overflow (excluding `MIN/-1`, `|q|` bounded and `|r|<|y|`). ∎

**Theorem I5.2 (Python floor/mod laws).** (a) Int: `x = (x//y)y + (x%y)`; `y>0 ⇒ 0 ≤ r < y`; `y<0 ⇒ y < r ≤ 0` — from I5.1 above and I4.4 for Big (with zero checks in `big_bin`, lines 1141-1157). (b) Float (`float_bin`, `1091-1124`): zero divisor fails; `FloorDiv` = `floor(x/y)` when finite else `q`; `Mod` = `rem_euclid(x, |y|) ∈ [0,|y|)`, then if `y<0 ∧ r≠0` returns `r - |y|`; mathematically satisfies floor identity up to IEEE-754 rounding (matches Python's Euclidean remainder formulation; differential coverage 54+93 float checks). Negative-base fractional pow returns `NaN` (no complex). Bitwise/shift on floats → `TypeError`. Mixed int/float conversion uses `num_to_f64` (lossy for big ints; deviation #14).

**Theorem I5.3 (no wrap/trap in core promotion layer).** Every operation in `int_bin`, `pow_int`, `big_bin`, `numeric_bin`, `py_neg`, `py_pos`, `py_invert` either returns the Python-correct value or fails with a `PyErr` (ZeroDivisionError, ValueError, TypeError, or explicit resource OverflowError). Overflowing i64 paths promote to BigInt; `py_neg(MIN)` promotes via `big_from_i64`; `py_invert` uses `~n` (fits for all i64).

**Proof.** `@overflow(wrap)` is applied only to `wrap_add/sub/mul/neg/shl` (`112-121`) and `wrap_div/rem` (`1039-1043`), so wrapping is explicit; all other i64 arithmetic is on overflow-free branches or guarded/redirected as analyzed above; error branches use `fail make_err`. Resource guards: BigInt left shift count >1,000,000 and exponent beyond i64 raise OverflowError. ∎ **Scope limit:** this theorem covers only the listed core functions; §3.10 #6 lists library traps (`range_len` with step MIN, `math.comb/perm/gcd/lcm`, huge format width) and `abs(MIN)` raising OverflowError instead of BigInt (#4).

### I6 — Value/environment invariants

**Theorem I6.** (1) `Value` is `Copy` (`@derive(Copy, std.Show)`, `value.blood:257`); every `Value` produced by a constructor or evaluation satisfies `WF_H`, and constructors allocate fresh valid slots. (2) Environment chains are acyclic and terminate at frame `0` (module) whose parent is `NO_ENV`. (3) Resolution order is locals → enclosing function frames → module → builtins, with `global`/`nonlocal` overrides; assignment targets the corresponding frame. (4) `.Unbound` is created only in function-local slots by `call_function`, and any read raises `UnboundLocalError` before leaking.

**Proof. [Paper].** *(1)* Constructors (`vm.blood:new_str` 443, `new_bytes` 453, `new_list` 459, `new_tuple` 465, `new_dict_empty` 546, `new_set_empty` 552, `new_instance` 558, `new_range` 564, `new_slice` 570, `new_bound` 576, `new_seq_iter` 582, `new_zip_iter` 588, `new_iter` 594; classes appended at `eval.blood:412-430`/`builtins.blood:498-503,570`) set `id = arena.len()` then push, so `id < new_len`; payload values are previously valid; induction over execution preserves `WF_H` because arenas only grow and mutations store evaluated `WF_H` values. Copying a `Value` copies tag+id, and slots are never removed. *(2)* `vm_init` pushes module frame `0` with `parent=NO_ENV` (`206-214`). `new_env(parent,kind)` (`602`) and `new_comp_env(parent)` (`615`) set `id = envs.len()` from an existing parent (closure env captured at definition; class frame parent is defining env; comp parent is current env). Thus `parent < id` whenever `parent ≠ NO_ENV`; by induction on `id`, parent chains strictly decrease to `0`, then `NO_ENV`; an edge always points to an older frame, so no cycle exists. *(3)* `env_get` (`653-668`) checks `NO_ENV` → builtins; if `s ∈ globals_decl`, reads `envs[0].vars[s]` else builtins; if `s ∈ nonlocals_decl`, calls `env_get_nonlocal(parent)` (`670-676`) skipping module frames (returns `None` if none); else own `vars(s)`, then recurses on `parent` (builtins at `NO_ENV`). `env_set` (`679-695`) writes `envs[0]` for global, the nearest enclosing non-module frame whose `vars` contains `s` for nonlocal (`find_nonlocal_frame`, `697-703`; NameError if none), else own `vars`. `env_define` (`706`) writes current frame (defs, params, imports, targets). Method/lambda closures skip class frames (`make_user_function` `176-178`, `.Lambda` `1027-1028`). *(4)* `Value.Unbound` is constructed only in `call_function` (`call.blood:63-65`) for each `sym ∈ FuncObj.locals` computed by `compute_locals` (`eval.blood:265-283`); lambdas have empty locals. Both name readers (`eval_expr .Name` `963-977`, `load_target .Name` `702-717`) test `v is .Unbound` and fail with `UnboundLocalError` before returning; assignment overwrites via `vars_set`, `del` removes, `env_delete` never returns values, and `dir`/`vars` inspect only module/instance/module attrs. So `.Unbound` cannot leak. A read of an outer function's still-`.Unbound` closure slot also passes through `eval_expr .Name` and raises `UnboundLocalError` (safe; CPython would call this a free-variable `NameError`). ∎

*Scoping caveats (deviations, see §3.10):* `scan_assigned`/`compute_locals` omit walrus (`NamedExpr`) and plain `import` targets, so such reads may fall through to enclosing scopes (#10); `Global`/`Nonlocal` statements declare only when executed rather than statically for the whole function (#9); `del` on a name pre-created as `.Unbound` succeeds silently instead of raising `UnboundLocalError` (and `env_delete` would search parent frames if the slot were absent) (#11).

**Verification:** `[Differential]` `t1_functions` 51, `t1_classes` 60, `t1_unpacking_scope` 47, `t2_closures_scoping` 39.

### I7 — Evaluation: determinism, progress, control flow, scoping

**Theorem I7.** (1) `exec_block` evaluates statements sequentially, returning the first non-`Normal` flow or propagating failure (`eval.blood:17-26`); `exec_stmt` dispatches syntax-directed (`33-158`). (2) Loops (`exec_while` `459-480`, `exec_for` `482-506`): `Continue` → next iteration; `Break` → exit and suppress `else`; `Return` → propagate and suppress `else`; `Normal` → continue; when iteration ends without `Break`, `else` (if non-empty) executes and its flow is returned, else `Normal`. (3) `try/except/else/finally` (`exec_try` `508-525`, `exec_try_inner` `527-542`, `handle_except` `561-590`): normal body flow `f` runs `else` iff `f = Normal` (its flow replaces `f`); an exception tries handlers in order, matching class/tuple-of-classes via `is_subclass` (must derive from `BaseException`, else TypeError) or bare handler (`typ = NO_ID`); first matching handler runs with the exception pushed on `exc_stack`, and its variable is deleted after the body on both normal and failing paths; `else` is skipped; unmatched exceptions propagate. `finally` always runs after the inner try/except/else result (normal, flow, or exception); a non-`Normal` flow or exception from `finally` overrides the pending outcome; otherwise the pending outcome/exception is resumed. (4) `exec_with` (`604-642`): items enter recursively left-to-right; optional target receives `__enter__()`; on normal completion or a flow, `__exit__(None,None,None)` is called then flow propagated; on exception, `__exit__(class_of(e), inst, None)` is called (with materialized instance), truthy return suppresses to `Normal`, else re-raise; nesting makes exits right-to-left. (5) Comprehensions allocate a fresh `Function` frame with `is_comp=true` via `new_comp_env` (`1122,1128,1138,1149`); targets bind there (no leak); elt/ifs read via parent; walrus `.NamedExpr` (`1154-1159`) targets the parent frame when `is_comp`, matching Python's enclosing-scope leak; set/dict comprehensions dedupe via `set_add`/`dict_set` (last duplicate dict value wins). **Generator expressions are eager** (`1148-1153`, deviation). (6) Evaluation is deterministic: syntax-directed rules, insertion-ordered `Vec` dict/set stores with linear `py_eq` scans, no clocks/randomness/addresses/I/O in domain. (7) Progress is partial: each AST node evaluates via finitely many smaller subnodes and finite collection loops, except user loops/unbounded recursion; `call_value` bounds depth at `vm.max_depth = 900`, failing with `RecursionError` and restoring `vm.depth` in both success and error paths (`call.blood:5-19`).

**Proof. [Paper].** Part 1 by induction on `block.len`; sequential composition returns first non-Normal. Part 2 by inspecting loop bodies: Flow has four constructors; `Break` sets `broke` and exits; `Return` is returned; `Continue`/`Normal` fall through; `broke` gates `else`. Part 3 splits on body outcome: `exec_try` wraps `exec_try_inner` in `try/catch`; catch runs `finalbody` and re-raises unless finalbody returns a non-Normal flow; success path runs `finalbody` and returns outcome unless finalbody flow overrides. Inside `exec_try_inner`, catch sets `caught=true` before `handle_except`; `else` runs iff `!caught ∧ f=Normal`. `handle_except` matches in order, pushes/pops `exc_stack`, deletes handler name in both normal/catch paths (`577-586`). Part 4 structural induction on item count: recursive call wrapped in try/catch; failure branch materializes error and calls `__exit__` with class/instance/None then tests suppression; success branch calls `__exit__(None,None,None)` and propagates inner flow; base case runs body. Part 5: fresh comp frame id; `assign_target` stays in it; `NamedExpr` selects parent iff `is_comp`; `comp_collect`/`comp_collect_dict` (`1251-1311`) recurse over `gens` with target assignment per item. Parts 6–7 structural induction, deterministic operations, depth restored in `call_value` catch and after dispatch. ∎

*Departures (see §3.10):* `.Compare` (`1000-1017`) never sets `going=false`, so chained comparisons evaluate all comparators and use the wrong intermediate after failure (`1 < 0 < 'a'` raises TypeError; side effects run) (#1); top-level `break`/`continue`/`return` flow is discarded by `run_source` (#12); `aug_assign` evaluates target base/index twice (#13); nested comprehension walrus binds to immediate comp frame (#10); class-body comps see class vars; GenExp eager.

**Verification:** `[Differential]` t1_control_flow 32, t1_exceptions 55, t2_exceptions_advanced 40, t1_comprehensions_lambda 47, t2_iteration 80, t2_closures_scoping 39, t1_unpacking_scope 47, t2_unpacking_del_assert 50, t3_decorators 38. Corpus does not catch #1 (later comparators are constants in checks).

### I8 — Exception safety, SystemExit, chaining

**Theorem I8.** (1) All lexer/parser/evaluator failures are `PyErr {cls,msg,line,has_obj,obj}` (`error.blood:99-105`) in the `fails { PyErr }` channel; `?` propagates; `exec_try`/`exec_with`/`getattr`/`hasattr`/iterator handling catch into Python semantics. (2) No panics on user errors — **except** the unchecked integer operations in §3.10 #6 (`math.comb`, `math.perm`, `math.gcd`, `math.lcm`, `range_len` with step MIN, huge format width), which trigger a Blood `integer_overflow` trap (process exit 101, uncatchable), violating the global no-panic property. (3) Uncaught `SystemExit` maps to exit code in `interpreter.uncaught_exit_code` (`59-73`): if `is_subclass(e.cls, CLS_SYSTEM_EXIT)`, materialize instance and inspect `args[0]`: `.Int(n)` → `(n & 0xFF).to_u8()`, `.Bool(b)` → 1/0, non-`.None` other → 1, absent/`.None` → 0; any other uncaught error → 1. Parse failures print a line `SyntaxError` and exit 1 (`run_source`, `12-22`). `format_uncaught` (`44-57`) prints `File "…", line N` if `e.line>0` (runtime errors often have `line=0`), then class name and message; `vm.err_out` is prepended. (4) `raise_error` (`672-698`) validates class/instance derives from `BaseException` (else TypeError); bare `raise` re-raises top of `vm.exc_stack` else RuntimeError("No active exception to reraise"). `set_exc_chain` (`644-670`): explicit `raise X from Y` (or `raise X`) evaluates cause if present (instantiating it if it is an exception class), sets `__cause__` (or `None`), `__context__` from top of `exc_stack` materialized (or `None`), and `__suppress_context__ = (cause_e != NO_ID)`. `get_attr` defaults exception instance `__cause__`/`__context__` to `None`, `__suppress_context__` to false (`attr.blood:291-301`). Handler bodies push active exception on `exc_stack` (`handle_except` `576`), so nested explicit raises get it as context; `raise ... from None` sets cause None and suppress true. Handler variable deletion occurs in both paths.

**Proof. [Paper].** Part 1 is signature/typing inspection plus catch sites; `PyErr` is primitive fields + optional `Value` materialization. Part 2 by inspection of the listed locations; counterexamples executed and recorded in §3.10 (traps exit 101). Part 3 direct from `interpreter.blood:44-73`; POSIX status masking. Part 4 direct from `set_exc_chain`/`raise_error`/`handle_except`; attributes stored under interned symbols and read by `get_attr`. ∎

*Caveats:* implicit errors raised by ordinary operations inside a handler are `make_err` `PyErr`s and never pass through `set_exc_chain`; when caught their instance lacks stored `__context__`, so `get_attr` returns `None` instead of the active exception. `raise X from Y` accepts non-exception non-None `Y` (CPython TypeError). Runtime traceback lines not filled. Explicit chaining, `from None`, suppression, handler deletion, finally ordering are tested by `t1_exceptions` (55) and `t2_exceptions_advanced` (40), all pass.

### I9 — BigInt arithmetic laws tested against CPython

**Theorem I9.** For canonical `BigInt`s `x,y,z` (and stated conditions): (L1) ring laws: `+` and `·` commutative/associative, distributivity, identities `0`, `1`, `-(-x)=x`; (L2) for `n ≥ 0`, `big_shr(big_shl(x,n),n) = x` (and on i64 `(x<<n)>>n = x` when no overflow, else promotion); (L3) `(x//y)·y + x%y = x` with I4.4 bounds/sign; (L4) `-x = ~x + 1`; (L5) `&,|,^` equal infinite two's-complement bit operations; (L6) for positive modulus `m`, `pow(a,e,m)` returns `r ∈ [0,m)` with `r ≡ a^e (mod m)` (and for `e<0`, `gcd(a,m)=1`, via modular inverse).

**Proof. [Paper].** (L1) Limb add/sub/mul are faithful base-`2^32` algorithms; intermediates fit `u64` (max word sum `2^64-1`, shown in I4.1), `big_norm` preserves value, canonical representation is unique (Def. 2.5); therefore each computes the exact integer operation and laws follow from `ℤ`. (L2) `big_shl` computes `x·2^n` exactly (`big_shl_abs` word shift + bit shift with carry; sign preserved). `big_shr(a,n)` computes `⌊a/2^n⌋`: for `a≥0`, `big_shr_abs` drops low `n` bits; for `a<0`, it computes `|a|>>n`, then adds 1 iff discarded low bits are nonzero (`big_any_bits_below`), giving `-⌈|a|/2^n⌉ = ⌊-|a|/2^n⌋`. Since `x·2^n` has low `n` bits zero, result is `x`. (L3) I4.4 / I5.1. (L4) Int `py_invert` is `~n`; `~n + 1 = -n` mathematically, with `~MIN = MAX` and `MAX+1` promoting via `add_checked → big_bin_i64`; Big `py_invert` (`ops.blood:1253-1256`) computes `big_sub(big_neg(b), big_one) = -b-1`, so `-(~b)-1 = b`. (L5) Let `n = max(|limbs a|,|limbs b|)+1`. `big_to_twos(a,n)` (`356-371`) places magnitude in low words (zero-extended), complements all `n` words, adds 1 if negative: the unique `n`-word two's-complement residue of `a mod 2^(32n)`. Extra word gives full sign extension (top word all 0 for nonnegative, all 1 for negative). Per-word `&/|/^` commutes with mod `2^(32n)`; result vector is the `n`-word two's-complement of the infinite bitwise result. `big_from_twos` (`373-390`) reads sign from top MSB, normalizes nonnegative, or complements+adds 1 to recover magnitude and negates. Thus exact two's-complement result (e.g. `-1 & 0xFF = 255`, `(-5) ^ 3 = -8`). (L6) `mod_pow` (`builtins.blood:753-768`) reduces base into `[0,m)` and runs binary exponentiation with `mul_mod`, which computes `a·b mod m` by double-and-add (`add_mod`: `a ≥ m-b ? a-(m-b) : a+b` stays `< m` without overflow; `dbl_mod` is `b=a`); invariant `result ≡ a^(processed bits) (mod m)`, `base` tracks squares; termination at `e=0` gives residue. `mod_inverse` (`770-799`) extended Euclid, fails ValueError if `gcd ≠ ±1`, reduces into `[0,|m|)`. ∎

**Deviation:** negative modulus: `mod_pow` uses `m=|md|` and returns the nonnegative residue; CPython returns residue with sign of modulus (`pow(2,3,-5) = -2`; pythonplon `3`). Congruence mod `|m|` holds, signed-residue law fails (§3.10 #15).

**Verification:** all laws `[Paper]`; `[Differential]` `t1_int_arithmetic` 63 checks (ring ops small/big, floor/mod signs, shifts, negative bitwise, `pow_mod` positive modulus, big overflow) and `t3_math_module` 118 (isqrt/gcd/lcm/factorial/comb/perm small, pow, floats). No randomized property tests or fuzzing exist.

### 3.10 Audit findings: real deviations/bugs observed (not fixed here)

Reproduced with existing `./pythonplon` vs CPython 3.9.6; these are discrepancies between implementation and the claimed/assumed Python semantics.

| # | Observed behavior (pythonplon vs CPython) | Location | Affects |
|---|---|---|---|
| 1 | Chained comparison does not short-circuit: `1 < 0 < 'a'` raises TypeError (CPython False); `x=[]; 1 < 0 < (x.append(1) or 2)` calls append (CPython does not). `going` never set false; result stays False once a link fails. | `eval.blood:eval_expr .Compare` 1000-1017 | I3/I7 |
| 2 | Non-ASCII f-string literal corrupted: `f"café"` → `'cafÃ\x83Â©'`; byte-wise `push_scalar`; `decode_fstr_literal` accepts bad hex as 0 and no `>0x10FFFF` check. | `parser.blood:parse_fstring_parts` 1403/1533, `decode_fstr_literal` 1333/1340 | I2 |
| 3 | Big non-decimal literals wrong: `0xFFFFFFFFFFFFFFFFFFFF` → `0`; `int("0x…",0)` → `0`; `int("FFFF…",16)` → OverflowError. `FLAG_BIG` set for hex/oct/bin but `eval_const` uses decimal-only `big_from_str`; `ctor_int` big fallback only base 10/0. | `lexer.blood:scan_number` 283-286; `parser.blood:parse_atom` 1038-1042; `eval.blood:eval_const` 1174-1177; `bigint.blood:big_from_str` 50-64; `builtins.blood:ctor_int` 1713-1730 | I4/I5 |
| 4 | `abs(-9223372036854775808)` raises OverflowError (CPython returns BigInt `2^63`). Should promote. | `builtins.blood:builtin_abs` 202-207 | I5 |
| 5 | Big-int attributes missing: `(2**100).bit_length()` → AttributeError (`big_method` unreachable via attribute; `get_attr` primitive arm omits `.Big`; `.real/.imag/.numerator/.denominator` also absent). | `attr.blood:get_attr` 449-464; `methods_coll.blood:big_method` 489 | I6/library |
| 6 | **Blood integer-overflow traps** (exit 101, uncatchable): `math.comb(100,50)`, `math.perm(100,50)`, `math.gcd(-9223372036854775808)`, `len(range(10,0,-9223372036854775808))`, `"{:999999999999999999999}".format(1)`. | `builtins.blood:math_comb` 1542, `math_perm` 1557, `math_gcd` 1512 (and `math_lcm`); `ops.blood:range_len` 71; `format.blood:format_value` 439 | I8/I5 |
| 7 | Slice assignment `start>stop` duplicates: `a=[0,1,2,3,4]; a[3:1]=[9]` → `[0,1,2,9,1,2,3,4]` (CPython `[0,1,2,9,3,4]`); step-1 branch copies `items[stop..n]` without clamping. Same for bytearray. | `attr.blood:subscript_set` 865-873 (list), 913-921 (bytearray) | I7/slicing |
| 8 | `"a\r\nb".splitlines()` → `['a\r','b']` (CPython `['a','b']`); non-keepends check tests `c=='\n'` after `c` captured as `'\r'`. Bytes version correct. | `methods_str.blood:splitlines_impl` 607-631 | I2/library |
| 9 | `global`/`nonlocal` effective only when executed: `x=1; def g():\n if False: global x\n x=2` leaves `x==1` (CPython 2); conditional `nonlocal` binds locally (outer returns 1 vs 2). | `eval.blood:exec_stmt .Global/.Nonlocal` 83-90, `scan_decls` 204-223, `compute_locals` 265-283; `vm.blood:env_declare_*` 710-716 | I6 |
| 10 | Walrus not in locals; nested comp scope: `y=10; def f():\n print(y); (y:=5)` prints 10 (CPython UnboundLocalError). `[[(z:=x) for x in [1]] for _ in [1]]; print(z)` → NameError (CPython 1). `scan_assigned` omits NamedExpr; `.NamedExpr` skips one level only. | `eval.blood:scan_assigned` 225-263, `.NamedExpr` 1154-1159 | I6/I7 |
| 11 | `del` of unassigned local: `gx=5; def h():\n del gx` succeeds silently and leaves `gx == 5` (CPython raises UnboundLocalError). `compute_locals` pre-creates `.Unbound` for delete targets; `env_delete` removes that slot returning true; if the slot were absent it would walk parent frames and could delete an outer binding. | `eval.blood:del_target` 805-812, `env_delete` 832-854 | I6 |
| 12 | Module-level `break`/`return` silently accepted: `print("before"); break; print("after")` prints before, exit 0 (CPython SyntaxError). `run_source` discards flow. | `eval.blood:exec_program` 29-31; `interpreter.blood:run_source` 25-36 | I7 |
| 13 | Augmented assignment evaluates target base/index twice: `a=[0]; calls=[]; def k(): calls.append(1); return 0; a[k()] += 1` → calls length 2 (CPython 1). | `eval.blood:aug_assign` 874-956, `load_target` 702-730, `assign_target` 732-755 | I7 |
| 14 | Mixed int/float comparisons lossy: `(2**53+1) == float(2**53)` → True (CPython False); Big/int converted to f64 via `num_to_f64`. | `ops.blood:py_eq` 243-256, `py_order` 396-413, `big_to_f64` 454-462 | I5 precision |
| 15 | Negative modulus pow wrong sign: `pow(2,3,-5)` → `3` (CPython `-2`); `mod_pow` uses `|md|`. | `builtins.blood:builtin_pow` 711-727, `mod_pow` 753-768 | I9 |
| 16 | `round` ignores `nd` for BigInts: `round(10**30+15,-1)` → unchanged (CPython `…020`); `round(5,-20)` → OverflowError (CPython 0). | `builtins.blood:builtin_round` 650-693, `pow10_i64` 695-700 | I5/library |
| 17 | Frozen-set mutation via unbound class method: `frozenset.add(fs,2)` mutates fs (CPython AttributeError); `unbound_builtin_method` maps CLS_FROZENSET to set method ids incl. mutators; `set_method` doesn't reject frozen for mutators. | `attr.blood:unbound_builtin_method` 192-202; `get_attr .Class` 360-365; `methods_coll.blood:set_method` 335-467 | I6 |
| 18 | F-string expression error line relative: `y = f"{1+}"` on line 2 reports line 1. | `parser.blood:parse_fstring_parts` 1515-1517 | I3 line accuracy |

These limit the implementation's actual conformance but do not invalidate the happy-path proofs I1–I9. Items #1,2,3,6,7,8,9,10,11,12,13,14 are observable semantic differences from CPython.

---

## 4. Proof Sketches and Verification Map

All mathematical proofs are **paper proofs**; "mechanized verification" means only executable tests (`[Differential]` vs CPython 3.9.6 and `[Unit]` Blood tests). No proof-assistant artifacts exist in the repository.

| Invariant | Proof argument | Code anchors (`file:function` lines) | Mechanized evidence / caveats |
|---|---|---|---|
| **I1** | Strict `pos` increase per loop; push/pop pairing; EOF flush | `lexer.blood:lex` 770; `run` 658; `handle_indent` 589; `adv` 60; `scan_operator` 501; `scan_digit_run` 153 | `[Unit]` 13 lexer tests; `[Differential]` all files parse |
| **I2** | UTF-8 width invariant in `append_plain`; escape case analysis; raw branch skips escapes | `lexer.blood:scan_string` 429; `append_plain` 392; `scan_escape` 304; `parser.blood:parse_string_literal` 1269; `decode_fstr_literal` 1333; `parse_fstring_parts` 1403 | `[Unit]` string/triple tests; `[Differential]` t1_strings 76, t2_string_methods 96, t2_string_format 83; **f-string bug #2** |
| **I3** | Table 3.1 by construction; fresh-append arena ids induction; line-bearing `syntax` | `parser.blood:parse_test` 678→`parse_atom` 1027; `parse_comparison` 745; `parse_factor` 876; `parse_power` 888; `ast.blood:add_expr` 238, `add_stmt` 244, `make_block` 250; `error.blood:syntax` 107 | `[Unit]` 15 parser tests; `[Differential]` all files; **#18 relative f-string line** |
| **I4** | Constructor case analysis `Canon`; `big_fits_i64` bounds; magnitude lexicographic order; long-division invariant + 3 sign cases | `bigint.blood:big_norm` 20; `big_from_u64/i64` 30/40; `big_add/mul` 185/206; `big_shl/shr` 280/286; `big_divmod_abs` 298; `big_divmod` 321; `big_fits_i64` 409; `big_to_value` 429; `big_cmp` 133 | `[Paper]` universal; `[Differential]` t1_int_arithmetic 63, t3_math 118; no randomized tests |
| **I5** | Checked/wrapping primitives; BigInt promotion; floor/mod sign split; float rem_euclid adjustment | `ops.blood:add_checked` 124; `mul_checked` 134; `int_bin` 992; `pow_int` 1049; `float_bin` 1091; `big_bin` 1126; `numeric_bin` 1199; `py_neg` 1216; `py_invert` 1250 | `[Differential]` t1_int_arithmetic 63, t1_float 54, t2_operator_nuances 89, t2_float_repr 93; **#3,4,6,14,16** |
| **I6** | Fresh arena append induction; parent-id strict decrease; `env_get/env_set` cases; `.Unbound` readers check | `value.blood:Value` 257; `vm.blood:vm_init` 153; constructors 443-598; `new_env` 602; `new_comp_env` 615; `env_get` 653; `env_set` 679; `call.blood:call_function` 56; `eval.blood:compute_locals` 265 | `[Differential]` t1_functions 51, t1_classes 60, t1_unpacking_scope 47, t2_closures_scoping 39; **#5,9,10,11,17** |
| **I7** | Structural induction; loop/try/with flow split; fresh comp frame; deterministic order; depth bound | `eval.blood:exec_block` 17; `exec_stmt` 33; `exec_while` 459; `exec_for` 482; `exec_try` 508; `exec_try_inner` 527; `handle_except` 561; `exec_with` 604; `comp_collect` 1251; `eval_expr` 960; `call.blood:call_value` 5 | `[Differential]` t1_control_flow 32, t1_exceptions 55, t2_exceptions_advanced 40, t2_iteration 80, etc.; **#1,7,8,12,13** |
| **I8** | `PyErr` channel; catch boundaries; SystemExit code extraction; explicit chaining attrs; cleanup | `error.blood:PyErr` 99; `eval.blood:set_exc_chain` 644; `raise_error` 672; `handle_except` 561; `interpreter.blood:run_source` 12; `uncaught_exit_code` 59; `format_uncaught` 44; `attr.blood` 291-301 | `[Differential]` t1_exceptions 55, t2_exceptions_advanced 40; **traps #6**; implicit `__context__` caveat |
| **I9** | `u64` limb bounds; shift floor identity; two's-complement wordwise operation; modular pow invariant | `bigint.blood:big_add` 185; `big_mul` 206; `big_shl/shr` 280/286; `big_to_twos/from_twos` 356/373; `big_bitop` 392; `ops.blood:py_invert` 1250; `builtins.blood:mod_pow` 753; `mod_inverse` 770 | `[Paper]` laws; `[Differential]` t1_int_arithmetic 63, t3_math 118; **negative-modulus #15** |

---

## 5. Differential Conformance Evidence

### 5.1 Corpus

`tests/conformance/` holds **35 self-contained deterministic Python 3.9 programs** with expected stdout in `expected/<name>.out` (optional `.status` when expected exit ≠ 0; none present, all expect 0):

* **t1 — 15 files, 894 checks**: `bool` 55, `builtins` 89, `classes` 60, `comprehensions_lambda` 47, `control_flow` 32, `dicts` 60, `exceptions` 55, `float` 54, `functions` 51, `int_arithmetic` 63, `lists` 70, `sets` 73, `strings` 76, `tuples` 62, `unpacking_scope` 47.
* **t2 — 12 files, 802 checks**: `classes_advanced` 49, `closures_scoping` 39, `dunders` 51, `exceptions_advanced` 40, `float_repr` 93, `iteration` 80, `operator_nuances` 89, `slicing` 73, `sorting` 59, `string_format` 83, `string_methods` 96, `unpacking_del_assert` 50.
* **t3 — 8 files, 586 checks**: `bytes_bytearray` 134, `context_managers` 32, `decorators` 38, `generators` 69, `math_module` 118, `metaclasses` 49, `properties` 52, `set_frozenset` 94.

Each file uses `check(label, got, want)` printing `PASS`/`FAIL` and ends with `SUMMARY passed=N failed=M`. Total checks from committed SUMMARY lines: **2282** (oracle prints `checks~2282`). Per `tests/conformance/README.md`, outputs avoid hash-order, `id()`, time, randomness, filesystem dependence.

### 5.2 Oracle methodology (`tests/tools/oracle.py`)

Stdlib-only script; discovers `tests/conformance/*.py` sorted, optional `--tier t1|t2|t3`, `--filter`. With `--bin BIN` (default `$PYTHONPLON_BIN` else `./pythonplon`), default args mode `file` runs `BIN <file>` with 10 s timeout, `stdin=DEVNULL`, `cwd=repo root`, capturing stdout/stderr bytes (`run_process`, 110-139). Compares stdout after normalizing line endings (`\r\n`/`\r` → `\n`, 49-51) byte-for-byte against `expected/<stem>.out`, and exit code against `.status` (default 0) (`compare_result`, 204-228); on failure prints unified diff first 40 lines and stderr if exit differs. `count_checks` (`58-68`) sums `SUMMARY passed=N failed=M` regex, else counts `PASS `/`FAIL ` lines; `cmd_compare` reads counts from **expected** bytes when available (`368`), so failing files still report expected counts. Runner exits 0 all pass, 1 any failure, 2 setup error. The oracle is CPython: `python3 --version` reported **Python 3.9.6**; expected transcripts were generated from that oracle (`--write-expected`).

### 5.3 Observed status (exact numbers)

Ran (without rebuilding; `./pythonplon` exists, 1,080,519 bytes):

```sh
cd /Users/joanmarc/dailywork/jmca/pythonplon
python3 tests/tools/oracle.py --bin ./pythonplon
```

Observed summary line:

```
SUMMARY mode=binary runner=/Users/joanmarc/dailywork/jmca/pythonplon/pythonplon \
  files_passed=33 files_failed=2 files_total=35 checks~2282
```

Exit status **1** (two failures). Breakdown: **t1 15/15 pass** (894 checks); **t2 12/12 pass** (802 checks); **t3 6/8 pass** — passing `t3_bytes_bytearray` 134, `t3_decorators` 38, `t3_math_module` 118, `t3_metaclasses` 49, `t3_properties` 52, `t3_set_frozenset` 94 (485 checks observed passing); failing two:

1. **`t3_generators.py`** — exit 1 vs expected 0; actual stdout empty vs 69-check expected transcript; stderr exactly **`RuntimeError: generators are not supported yet`**. Cause: `yield`/`yield from` parse (`parser.blood:parse_yield` 1144) but evaluation fails in `eval.blood:eval_expr` line 1162 (`.Yield(_) | .YieldFrom(_) => fail make_err(CLS_RUNTIME_ERROR, "generators are not supported yet")`). Explicit known gap.
2. **`t3_context_managers.py`** — exit 1 vs expected 0; actual stdout empty vs 32-check expected transcript; stderr exactly **`ModuleNotFoundError: No module named 'contextlib'`**, from line 2 `import contextlib`; `modules.blood:import_module` (13-25) supports only `math` and `sys`. **This is not the generator error.** The `with` statement / `__enter__` / `__exit__` protocol is implemented (`eval.blood:exec_with` 604-642); the file also exercises `contextlib.contextmanager`/`suppress`, which are absent. Thus the briefing's claim that both failures stem from missing `yield` is corrected: only `t3_generators` fails with the yield error; `t3_context_managers` fails due to missing `contextlib`.

Observed 33/35, 2282 checks, all t1/t2 passing, 6/8 t3 passing matches the claimed status; exact errors and distinct context_managers cause recorded. **Coverage caveat:** the corpus is deterministic curated examples; none of the §3.10 defects are caught by it (e.g., comparison short-circuit checks use constant later comparators; `bit_length_big` uses small int 256; no big hex literals; no `abs(MIN)`; etc.), so 33/35 is evidence, not proof of full conformance.

---

## 6. Known Gaps and Future Work

### 6.1 Language/runtime gaps

* **Generators/coroutines**: implement `yield`, `yield from`, `send`, `throw`, `close`, lazy generator expressions (currently eager `seq_pool` iterators), `async`/`await`; requires resumable evaluation frames/continuations; currently `t3_generators` fails with `RuntimeError: generators are not supported yet`.
* **contextlib**: missing module causes `t3_context_managers` failure; add `contextmanager`, `suppress`, `closing`, `ExitStack`; `with` protocol already works.
* **Complex numbers**: no complex type; negative-base fractional float pow returns `NaN`; math domain behavior differs.
* **GC/memory reclamation**: arenas append-only and never freed; no reference counting or cycle collector; snapshot pools retain data. Need arena compaction/indirection or GC.
* **Unicode completeness**: ASCII-only case mapping, heuristic character-class ranges (`methods_str.blood:10-53`), limited codecs (UTF-8/ASCII/Latin-1), no normalization/unicodedata, f-string literal decode bug (#2).
* **Performance**: linear-scan dict/set (Vec + `py_eq`), schoolbook bigints, tree-walking evaluator with clones, O(n²) decimal conversion; no bytecode/JIT; resource caps (recursion 900, shift 1e6).

### 6.2 Correctness fixes from the §3.10 audit (prioritized)

1. Guard/eliminate overflow traps: `math_comb`, `math_perm`, `math_gcd`, `math_lcm`, `range_len` (`-r.step`), format width parsing; promote `abs(i64::MIN)` to BigInt.
2. Fix eval semantics: comparison chaining short-circuit (#1); augmented-assignment single target evaluation (#13); reject module-level break/continue/return (#12); slice assignment `start>stop` (#7); `str.splitlines` CRLF (#8); static `global`/`nonlocal` declaration analysis (#9); walrus/import local detection and nested comp scope (#10); `del` local semantics (#11); exact int/float comparisons (#14).
3. Fix decoding/literals: f-string UTF-8 text and strict hex/bounds (#2), f-string error lines (#18); radix-aware BigInt literal/int parsing (#3).
4. Library/object model: `.Big` attributes (#5); `frozenset` unbound mutators (#17); `round` Big/negative nd (#16); negative-modulus `pow` sign (#15).
5. Exceptions: populate `__context__` for implicit errors during handlers; fill runtime `PyErr.line` when available; reject non-exception `raise ... from Y`.

### 6.3 Verification roadmap

Add randomized/property-based differential tests for I9/I5 and lexer/parser round-trips; add regression corpus files for every §3.10 defect before fixing; consider Lean/Coq/Isabelle formalization of the BigInt theory and parser precedence table for machine-checked assurance (none exists today); model resource limits explicitly in the semantics.

---

## Appendix A — Implementation Evidence Map

Files inspected for this specification (all under `/Users/joanmarc/dailywork/jmca/pythonplon`):

| Area | Files | Role in this document |
|---|---|---|
| Values/heap/errors | `src/domain/value.blood`, `vm.blood`, `error.blood` | I4, I6, I8; arena and env models (§2.3–2.6) |
| Front end | `src/domain/token.blood`, `lexer.blood`, `ast.blood`, `parser.blood`, `lexer_tests.blood`, `parser_tests.blood` | I1, I2, I3; Tables 3.1; unit test evidence |
| Numerics | `src/domain/bigint.blood`, `ops.blood` | I4, I5, I9; floor/mod and promotion proofs |
| Evaluation | `src/domain/eval.blood`, `call.blood`, `attr.blood`, `iter.blood` | I6, I7, I8; control flow, scoping, attributes/slicing |
| Library | `src/domain/format.blood`, `builtins.blood`, `methods.blood`, `methods_str.blood`, `methods_coll.blood`, `bytes_methods.blood`, `modules.blood` | I2, I8, I9; §3.10 findings; §6 gaps |
| Application/adapters | `src/application/interpreter.blood`, `src/adapters/cli.blood`, `src/adapters/loaders.blood`, `src/ports/source_loader.blood` | SystemExit/exit-code mapping (I8); trust boundary (§1.3) |
| Docs/corpus | `ARCHITECTURE.md`, `tests/conformance/README.md`, `tests/conformance/*.py`, `tests/conformance/expected/*.out`, `tests/tools/oracle.py`, `AGENTS.md`, `package.blood` | §5 oracle methodology and observed status |

Commands executed for the conformance evidence (no rebuild, no source/test modification):

```sh
python3 tests/tools/oracle.py --bin ./pythonplon          # exit 1: 33/35 files, 2282 checks
python3 tests/tools/oracle.py --bin ./pythonplon --json   # machine-readable per-file records
python3 --version                                         # Python 3.9.6 (oracle)
```

Additional targeted repro programs were run under both `python3` and `./pythonplon` in `/tmp` to confirm the §3.10 findings; they are not committed to the corpus. Only `docs/formal/PROOFS.md` was added to the repository.

---

*End of document. Code citations reference `src/domain/` and `src/application/` as read during this audit.*


---

## Addendum: generators, yield from, and contextlib (implemented after the audit)

The scope section above listed generators/contextlib as out of scope at the time of the original
review. They have since been implemented, and the differential corpus is now 35/35 files passing:

- **I10 — Generator frame preservation.** A suspended `GenObj` stores exactly the state needed to
  resume a computation: `ip` (next instruction), `stack` (operand stack at the suspended `YieldOp`),
  `env` (frame environment with locals/parameters), `yield_ip` (for routing `throw`/`close` through
  the try-tables that covered the yield instruction), `deleg` (active `yield from` delegate) and
  completion/exception state (`leave_kind`/`leave_value`/`leave_ip`, pending and active exception).
  Resuming executes from `ip` with the saved stack; `YieldOp` pushes the sent value on resume, so
  `value = yield x` continues as an expression. Because compiled bytecode keeps all control flow in
  `ops` and all dynamic state in `GenObj`, suspension never depends on the native call stack.
- **I11 — Try/finally and exception routing across suspension.** Each `GenCode` carries static
  `TryInfo` entries with instruction ranges and stack-depth mark slots (`MarkTry`). On any error
  (including `throw()`/`close()` injected at a suspended yield), `gen_route_exception` selects the
  innermost covering entry by greatest start (ties broken by table order, `Except` before
  `Finally`), restores the operand stack to the marked depth and jumps to the dispatch or finally
  handler. `FinallyExit` cascades pending exceptions and `return`/`break`/`continue` completions
  through nested finalizers; `ClearPending` prevents normal handler completion from re-raising.
  Case analysis mirrors CPython's `SETUP_FINALLY` semantics for the tested statement shapes.
- **I12 — Delegation (`yield from`).** `YieldFromOp` stores the sub-iterator in `deleg`;
  `GenObj` forwards `send`, `throw` and `close` to delegated generators and forwards uncaught
  exceptions at the yield-from site so enclosing `try` blocks catch them; completion values of
  delegated generators become the expression result; non-generator iterators are advanced with
  `py_next` and receive no non-None sends.
- **I13 — `contextlib` contract.** `contextmanager(f)` wraps calls in a generator-backed context
  manager: `__enter__` advances once and fails `RuntimeError("generator didn't yield")` if the
  generator stops; `__exit__` with no exception advances and fails `RuntimeError("generator didn't
  stop")` if it yields; with an exception it throws the exception at the yield point, returns true
  when the generator stops (suppressing), and propagates errors raised out of the generator.
  `suppress(*excs).__exit__` returns true exactly when the active exception class is a subclass of
  one of the stored classes. Verified by `t3_context_managers.py` (32 checks) and embedding tests.

These invariants are stated and argued on paper at the same level as I1–I9; the exhaustive
executable evidence remains the differential corpus (69 generator checks + 32 context-manager
checks) and the Blood unit tests. A machine-checked (Lean/Coq) treatment of the generator VM
remains future work.


## Addendum: module loading and dynamic programs (I14–I15)

- **I14 — Shared arena module import.** Every file module parsed by `parse_into` appends to the
  existing `Program` arena; ids returned for new expressions/statements/symbols are fresh, so
  previously parsed main-program AST ids never move. Module execution registers the module in
  `Vm.sys_modules` and `Vm.modules` before running its block (enabling cyclic imports to observe
  partial modules) and marks it `ok = false` plus unregisters it when execution fails. Module
  attributes read/write the live module environment, so `import` statements in a module and later
  attribute access see one namespace. Imports were validated by 35/35 conformance files and the
  vendored CPython test subset.
- **I15 — Dynamic `eval`/`exec` program identity.** A runtime `eval`/`exec` clones the currently
  executing `Program`, aligns its symbol vector with the VM's interned symbols, appends the
  dynamically parsed AST (`parse_into`) and stores the result in `Vm.dyn_progs`; the cloned prefix
  preserves all ids of functions from the caller's program. `FuncObj.dyn_prog` records which
  program contains a function's AST, and `call_function` dispatches to that program (cloned from the
  VM store), so dynamic functions may call back into main-code functions and vice versa without
  dangling ids. `eval` returns the expression value; `exec` writes updated env bindings back to
  provided globals/locals dictionaries. This is exercised by `test_decorators` (`eval`/`exec`
  compile errors), `test_class`, and the Blood embedding tests.


## Addendum: complex values and coroutines (I16–I17)

- **I16 — Complex numeric tower.** `Value::Complex(id)` is an immutable arena cell; every
  arithmetic path (`numeric_bin`), equality (`py_eq`), hash (`py_hash`) and unary operation either
  coerces both numeric operands into `ComplexObj` pairs or rejects the operation with `TypeError`.
  Complex equality compares both components with IEEE semantics (`NaN != NaN`, `-0.0 == 0.0`) and
  hash is `h(re) + 1000003*h(im)` so equal numeric values (`1`, `1.0`, `1+0j`) hash equal.
  Division normalizes by the larger component (avoiding intermediate overflow); zero divisors
  fail `ZeroDivisionError`. Real powers use `pow(|z|, e)` when the exponent is real, matching
  CPython's rounding; complex-exponent powers use `exp(w(log|z| + i arg z))`; integer real
  exponents use repeated squaring. Verified by `t3_complex_numbers.py` (64 checks) and embedded
  tests.
- **I17 — Coroutine/async-generator state machine and suspension.** Async functions reuse the
  resumable generator VM: `GenObj.kind` selects `generator`/`coroutine`/`async_generator` class
  identity; `await` compiles to `AwaitOp`, which sets `GenObj.deleg` to the awaited coroutine,
  `__await__` iterator or async-generator wrapper. Delegation propagates suspended yields outward
  (`awaiting_await = true` when `gen_run` yields through a delegation, `false` on a real `YieldOp`)
  and forwards `send`/`throw`/`close` back into the delegate. Async-generator `__anext__`/
  `asend`/`athrow`/`aclose` wrappers (`async_wrap_target` GenObjs) turn an inner await suspension
  into an outward yield and an actual async-generator yield into a `Returned` value for the
  enclosing `await`, raising `StopAsyncIteration` at generator return. `async for` and async
  comprehension/genexpr clauses compile to try tables catching `StopAsyncIteration` around
  `__anext__` + `AwaitOp`; `with`/`async with` compile to try/finally finalizers using
  `WithExitArgs`/`WithExitDone` to pass pending exception state through the same `GenObj.pend_*`
  fields as generator finally blocks and clear it when suppression is returned. Parser scope
  tracking rejects `await` outside async functions, `yield from` inside async functions, and
  `return value` in async generators before execution.
- **I18 — Cooperative asyncio scheduling.** The `asyncio` shim maintains a ready queue and sorted
  timer queue over a real monotonic clock (`std.perf.now_ns`). `Task` is a `Future` that steps its coroutine with
  `send(None)` via `call_soon`; when the coroutine yields a pending `Future` (through the
  `__await__` generator), the task attaches a completion callback that schedules the next step;
  when it yields `None`/other control, the task is rescheduled on the ready queue. `Future`
  completion runs callbacks that only schedule tasks (never re-enter user coroutines directly
  from `set_result` in the task step), preserving cooperative scheduling. `gather` starts all
  child tasks before awaiting their shared outer Future; `wait_for` races a task against a timer
  and cancels on timeout; `Event`/`Lock`/`Semaphore`/`Queue`/`Condition` wake waiters through
  futures. When the ready queue is empty and timers exist, the loop waits until the earliest real
  timer deadline before firing due timers. UTC wall time (`time.time()`) is `wall_base_epoch_ns`
  (captured at startup from `std.time.wall_ns()` by the CLI or an embedding host) plus the
  monotonic elapsed delta since capture, so `time.time()` advances at real UTC rate without
  needing a per-call host clock service inside domain code. Verified by `t3_async_await.py`
  (31 checks), 52 Blood tests, and CPython test suite gates.


## Addendum: `os`/`io`/`re` shims (I19–I20)

- **I19 — Regex matcher termination and leftmost-first semantics.** The regex parser builds an
  immutable node tree; matching uses generator backtracking over `(pos, captures)` states. Every
  consuming node advances `pos`; repeat nodes skip zero-width child expansions (`p2 == pos`), so
  repetition cannot loop forever; `^`/`$`/lookaround are zero-width and lookbehind is checked via
  fixed-width start positions. `_find_from` scans start positions left-to-right and returns the
  first yielded match, matching Python leftmost-first alternation/greedy/lazy ordering.
  `finditer`/`findall`/`split` advance one character after an empty match, preventing infinite
  scans over zero-width patterns. Verified differentially by `t3_stdlib_os_io_re.py` (92 checks)
  and embedded tests.
- **I20 — Host filesystem and IO invariants.** `domain/host_fs.blood` calls `std.sys.Fs` for
  every file/dir/stat operation and maps `std.sys.IoKind` failures to the Python exception classes
  (`NotFound`→FileNotFoundError, `Exists`→FileExistsError, `IsDir`→IsADirectoryError,
  `NotDir`→NotADirectoryError, `Denied/NotPermitted`→PermissionError, other→OSError). The `_vfs`
  shim resolves relative paths against the interpreter cwd initialized from
  `std.sys.Fs.resolve(".")`; `chdir` updates that cwd after verifying a directory exists, while all
  native operations receive absolute paths, so relative-path semantics stay consistent despite the
  host process cwd. `os.stat` converts host `std.sys.Stat` fields into `stat_result`; `FileIO`
  performs whole-file reads and position-spliced writes through the native primitives, so writes
  are immediately visible on the host disk and `read`/`seek`/`write`/`truncate` agree with the
  underlying bytes; `os.rmdir` verifies emptiness before `remove_tree`. `std.sys.Fs` is declared
  explicitly by the runtime call graph and supplied by the host (`SystemFs` auto-wired in `main`,
  `provide { std.sys.SystemFs, std.sys.SystemProcess, std.sys.Net.Live, std.sys.Random.Live,
  std.sys.Threads.Live }` in tests).
- **I22 — Bounded execution and cryptographic randomness.** `Vm.max_steps`/`Vm.deadline_ns` are
  checked by `vm_tick` on every tree-walkstatement/expression (and generator bytecode step) when
  limits are active; exceeding either raises `TimeoutError` (`CLS_TIMEOUT_ERROR`), making
  non-terminating loops and runaway generators terminate with exit code 1. `os.urandom` calls
  `host_random_bytes`, the only path into `std.sys.Random`, and the returned `Vec<u8>` is copied
  into the VM bytes arena.
- **I21 — Host capability bridges.** `host_proc.blood` invokes `std.sys.Process.run_status` on
  an argv list (building `std.sys.Command` with `command`/`arg`/`in_dir`) and returns
  `(status, stdout, stderr)` tuples mapped to `subprocess`'s `returncode`/output; `host_env.blood`
  enumerates `std.sys.Env.vars()` into a string tuple list read once by `os.environ`;
  `host_net.blood` parses `host:port` into `std.sys.SocketAddr`, connects/listens/accepts through
  `std.sys.Net`, and passes raw integer fds to the `socket` shim (`Net.send`/`recv_upto`/`close`).
  Each bridge is the only place declaring its capability; propagation to callers is mechanical
  (verified by `blood check`), so a host cannot reach process/env/socket effects without providing
  the corresponding layer. `os.stat` resolves symlinks before `std.sys.Fs.stat`, `os.lstat` uses
  raw stat; `host_io_error` attaches `IoKind`-derived `errno`/filename to `PyErr` and
  `materialize_err` copies them to Python exception attributes.
- **I23 — OS-thread VM ownership handoff.** A linear `Vm` embeds a
  `Shared<Mutex<Option<Vm>>>` holder plus a shared thread-handle registry. Every OS thread owns
  at most one live `Vm` in a local stack slot; blocking builtins swap that slot with an empty
  placeholder (`std.mem.replace`), publish the live `Vm` into the holder, wait/yield, then
  reacquire and restore it. Because the holder contains at most one `Vm`, only one OS thread can
  execute Python at any instant (GIL invariant), while blocked threads are real OS threads that
  release the VM. The worker entry captures an immutable `Program` clone and a task tuple id;
  thread lifetime and `join` are synchronized by per-thread sentinel locks, and `vm_dispose`
  releases the live VM to the holder before joining registry handles, preventing deadlock when
  unjoined/daemon threads remain at program exit. When threads are active, evaluation
  checkpoints (`vm_thread_checkpoint`) periodically perform a zero-duration yield so CPU-bound
  threads interleave while the single-live-Vm invariant is preserved. A conservative purity
  checker (`func_is_pure`) admits function targets that touch only parameters/locals, constants,
  arithmetic/boolean/comparison ops, control flow, containers built from pure subexpressions,
  and non-I/O builtins (no attributes, subscripts, lambdas, comprehensions, globals/nonlocals or
  dynamic calls); such targets execute on a deep `vm_clone` private VM after releasing the shared
  VM, so their OS threads run bytecode simultaneously without the GIL, then reacquire the shared
  VM, merge captured output and re-raise any uncaught error by class/message. `func_is_mergeable`
  extends the admitted subset with global names, subscript reads/writes, `append`/`extend`
  calls, safe builtins and `with` blocks; those targets run on a private clone with a base
  snapshot and their changes are merged into the shared VM under the holder mutex via
  `merge_shared` (additive integer/float deltas, list prefix/suffix and element merges, dict/set
  key diffs, env variable merges), so the shared heap has no concurrent unsynchronized writers.

## Addendum: optimization fast paths (I24)

- **I24 — Optimization fast paths preserve the formal semantics.** (a) `call_function_fast` is
  selected only when `FuncObj.fast_ok` holds (ordinary positional-only parameters, no defaults
  beyond exact arity, no closures/globals/nonlocals, not generator/coroutine/lambda/dynamic) and
  `frame_safe` is set only by the conservative AST walker that rejects nested `def`/`class`/lambda/
  generator expressions. Only `frame_safe` frames are returned to `Vm.free_envs`; a completed frame
  has no live closure references, and any recycled id's parent is an active ancestor frame, so
  environment chains remain acyclic; all other calls use the original allocating path. (b) `InstObj`
  stores two inline attributes plus an overflow `Vec`; `inst_attr_find/set/at/all/del/set_all_attrs`
  reproduce first-match update and insertion-order iteration of `Vec<(u32, Value)>`, and every
  reader/writer uses these helpers. Class constructor/`__setattr__` caches are invalidated for all
  classes whenever any class attribute is set or deleted. (c) Evaluator fast paths (`Name`/`Attr`/
  `Bin`/`Compare` local reads, integer augmented assignment, special `while`/`range`/`list` loops,
  `list.append`, int-key dict get/set, range comprehensions, all-int sort) trigger only on exact
  type/shape preconditions and otherwise fall through to the generic operations; arithmetic checks
  overflow and falls back to the numeric tower. (d) Lazy shim loading parses the same embedded shim
  modules requested by statically reachable imports (transitively, including file modules); scripts
  mentioning dynamic import mechanisms (`__import__`, `importlib`, `import_module`, `exec(`,
  `eval(`, `compile(`) pre-load every shim, and `open` seeds the `io` shim, preserving runtime
  builtin behavior. A CLI script with no static imports, no dynamic markers and no `open` skips
  module-root probing, shim loading, environment snapshot and wall-clock capture; hidden host
  builtins are registered only when `prog.mod_infos` is non-empty (the public Python surface is
  unchanged). `builtin_vars` is a dense `Vec<Option<Value>>` indexed by symbol with bounds-checked
  misses, equivalent to the former map; no-thread `vm_dispose` releases the holder/registry
  directly because no worker can hold a VM. (e) Instance attribute symbols are interned per class
  in `ClassObj.slot0`/`slot1`; instances are stored as per-class `InstChunk`s containing two
  `Vec<Value>` columns and one-byte order/overflow flags, with `id = chunk * 32768 + offset`
  (chunking changes storage only, not ids/equality). `Unbound` marks a missing slot; flags record
  slot insertion order and whether the instance has migrated to the `Vm.instance_extra` overflow
  vector (looked up through `Vm.inst_overflow`). `inst_attr_find/set/at/all/del/set_all_attrs`
  preserve first-match update, deletion, and insertion-order iteration for up to two inline slots
  and arbitrary overflow attributes. The dictionary
  hash index is an open-addressed `Vec<u32>` table of entry indexes (empty slot `u32::MAX`, load
  factor 0.7, stored hashes in `dict_hashes` for rehash on resize/deletion); lookups compare keys
  with `values_identical` or `py_eq`, and insertion order remains the entries vector order.
  `sort_sequence` reuses the input `Vec<Value>` buffer and `list.sort` swaps the list contents in
  place; sorting permutation and key/reverse semantics are unchanged. Differential conformance
  (39 files, ~2545 checks), vendored CPython tests (15 files, 88 tests), and Blood tests remain the
  executable gate for these invariants. (f) Startup fast paths: `parse_source` returns the empty
  `Program` for a source containing only ASCII whitespace without calling the lexer/parser; a
  parsed module whose body is empty or all `Pass` statements and has no host bindings returns the
  empty outcome without constructing a VM (no observable Python state exists, so no globals,
  output, imports or errors can differ); any other body or non-empty bindings take the full
  interpreter path.

## Addendum: realistic-workload fast paths (I25)

- **I25 — Workload fast paths preserve fallback semantics.**
  (a) **Loader**: `shim_has_dynamic` only matches identifier-boundary calls to builtins
  `__import__`/`import_module`/`exec`/`eval`/`compile` (not `.compile(` or `def compile`), so
  ordinary `re.compile` use does not force all shims to load; `module_has_dynamic_import` is the
  narrower `__import__`/`import_module`/`importlib` test used while loading module sources. During
  AOT import collection, user program bodies and local/non-last-root modules recurse into function
  bodies (preserving lazy imports in user code); stdlib roots skip function-local imports except a
  module-level `__getattr__` (PEP 562, required for `concurrent.futures` lazy executors), and
  non-`__main__` modules skip `if __name__ == "__main__"` bodies because the guard is false at
  import time. These are purely AOT dependency choices; runtime import resolution still requires
  the module to be registered.
  (b) **Fast calls with defaults**: `call_function_fast` uses the fast path when `fast_ok` holds,
  `nargs <= nparams`, and every omitted parameter has `default != NO_ID`; it binds defaults from
  `FuncObj.defaults` into the new env. Any missing required parameter, keyword/vararg function or
  arity mismatch still goes through `call_function_in_prog`, preserving errors and binding order.
  Frame recycling (`frame_safe`) is unchanged.
  (c) **Native regex**: `_fast_compile` validates that the parsed pattern is a `seq` of supported
  token kinds (`lit`, `altcap`, `gstart`/`gend`, `cls`, `rep`, anchors) and returns `None`
  otherwise; `__pythonplon_re_fast` reimplements the token semantics and returns the same span list
  or `None`. `Pattern.match` only takes it for non-bytes ASCII text, and falls back to the
  Python backtracking engine otherwise. `__pythonplon_re_groups` is used only for `default is None`
  and non-bytes matches; bytes/default/multi-group cases keep the Python loop. `Match` stores one
  `_data` tuple; properties expose the same `re/string/pos/endpos/_spans/_text/_as_bytes` values
  and mutating state is not supported by the API.
  (d) **CSV/StringIO**: the native writer path is chosen only for the standard fast dialect
  (`delimiter=","`, `quotechar='"'`, `QUOTE_MINIMAL`, no escapechar, `doublequote=True`), and
  returns `None` (falling back to the Python writer) for unsupported row item types or non-open/
  non-StringIO targets; native append requires `pos == len(_buf)+_chunk_len` and a default newline
  so the chunked StringIO model is unchanged. The native reader path is used only when the text
  has no quotechar/escapechar and quoting is not `QUOTE_ALL`; otherwise the Python parser runs.
  Blank-line rows are `[]` in both paths (CPython semantics). StringIO attribute reordering only
  changes inline slot assignment; `write` fast branch preserves closed check, type check, newline
  translation, position semantics and return length.
  (e) **Percent formatting**: `percent_fast_simple` is used only for tuple arguments and a format
  string whose specifications are exactly `%%`, `%s`, `%d` with no flags/width/precision and
  supported scalar values (`str/int/bool/float/None` for `%s`, `int/bool` for `%d`) and exact
  argument count; otherwise the original formatter runs unchanged (preserving widths, errors,
  mappings and custom conversions).
  (f) **Evidence**: conformance was expanded with CSV writer types/escaping/dialects, unquoted and
  CRLF/blank-line reading, `QUOTE_NONNUMERIC`, StringIO branch writes/seek/closed error, regex fast
  groups/defaults/bytes fallback, and percent fast/fallback checks; final gates are 39/39 oracle
  files (~2575 checks), 15/15 CPython files (88 tests), 70/70 Blood tests, and byte-identical
  realistic workload outputs.

## Addendum: persistent interactive REPL (I26)

- **I26 — Persistent REPL session invariants.**
  (a) **Arena alignment**: before `repl_parse` appends AST via `parse_into`, `vm_align_program`
  pads `Program.symbols`, `str_pool`, and `bytes_pool` to the lengths of `Vm.symbols`,
  `Vm.const_strings`, and `Vm.const_bytes`, copying symbol names and string/bytes contents from
  the VM so parser-assigned ids cannot collide with dynamic `eval`/`exec` or runtime-created
  symbols/constants. Syntax is first dry-run with `parse_source` on a fresh program; a syntax
  error returns without mutating the live arena. After `parse_into` (and after module loading or a
  failed second parse), `vm_sync_program` appends new VM symbols and allocates new constant
  strings/bytes in lockstep so AST symbol/constant ids equal VM table indices. The same helpers
  back `eval_or_exec`, fixing repeated dynamic string/bytes constants.
  (b) **State persistence and lifetimes**: one `Program` and one `Vm` live across entries;
  functions/classes keep AST ids in the append-only arena and globals in `Vm.envs[0]`;
  `repl_close` calls `vm_dispose` exactly once; the adapter loop wraps its body so an I/O failure
  still disposes the session before propagating.
  (c) **Expression display**: `Vm.repl_echo` is enabled only around `repl_exec_block`; `exec_stmt`
  displays `.Expr` results only when `repl_echo && env == 0`, skipping `None`; top-level
  expressions inside `if`/`for` stay in env 0 and display (CPython single mode), while function,
  class, comprehension, and dynamic `eval`/`exec` environments have `env != 0` and do not display.
  `exec_program_block` maps non-`Normal` flows to the same `SyntaxError`s as `exec_program`; `_` is
  stored in `builtin_vars` and any materialized `builtins` module, and display `repr` failures
  propagate to the entry error boundary.
  (d) **Error/exit recovery**: each entry resets `cur_env`, transient depths, `exc_stack`,
  per-entry step budget, and captures `PyErr`; only `SystemExit` (when `stop_on_exit` is true)
  sets `stop` and extracts the exit code/message; `-i` after a script or `-c` runs the initial
  block with `stop_on_exit=false`, prints its traceback, and continues into the REPL, matching
  CPython. Output/error buffers are drained and cleared per entry; `TimeoutError` from
  `--max-steps`/`--timeout-ms` returns to the prompt with a fresh budget.
  (e) **Input completeness**: `repl_input_status` is pure and uses a dry-run parse to classify
  empty/comment input, incomplete inputs (open brackets/triple-quoted strings/expected indented
  block/trailing backslash), complete inputs, and invalid syntax. The adapter state machine waits
  for an empty line (`\n`/`\r\n`) for compound statements, rejects unindented non-clause
  statements before that empty line with a `SyntaxError` (CPython interactive single-mode rule),
  preserves blank lines inside lexically open constructs, ignores top-level blank/comment lines,
  flushes pending input at EOF (returning to the primary prompt for the next EOF), and never
  mutates the live `Program` until the final complete parse. `exit()`/`quit()` accept one
  positional or `code=` keyword and reject extras; `sys.exit` rejects keywords and extra args;
  oversized integer exit codes map to 255 without a message; `__file__` is removed from env 0
  after `-i script.py` before the interactive loop; module roots include `.` for relative script
  and `-c` invocations.
  (f) **Modules/effects**: all shims are registered before `vm_init` so `has_modules` registers
  host bridge builtins; static imports in each entry run `load_module_tree_for_block` before
  execution; `HostGuard` remains in every app/domain execution signature; `sys.ps1`/`sys.ps2` are
  read from the live `sys` module each prompt; `-i`/`-q`/`-`/no-arg tty vs pipe routing is in the
  CLI adapter only. Verified by the Blood REPL/editor/completion tests, 45 differential REPL
  scenarios, 4 real-PTY checks (including the editor/interrupt/input/streaming session), the
  `docs/repl/` visual capture, and the full oracle/CPython gates.

## Addendum: REPL terminal layer, streaming I/O and interrupts (I27)

- **I27 — Interactive layer invariants.**
  (a) **Pure line editor**: `EditorState.cursor` is always a grapheme boundary in `buf`; all
  cursor moves/deletes use `std.text.{prev_grapheme,next_grapheme}`, insertion/deletion rebuilds
  the string only at checked byte offsets, and `editor_cell_at` computes rows/columns from
  `str_width_range` with explicit prompt/continuation columns and soft wraps. History navigation
  saves/restores a draft at the live end, deduplicates consecutive identical entries, drops blank
  entries, and bounds length to the configured limit. Bracketed paste normalizes CR/CRLF to LF
  before insertion; Enter submits the whole buffer; Ctrl-C clears the buffer and returns Cancel;
  Ctrl-D deletes at a nonempty cursor and returns Eof only on an empty buffer.
  (b) **Completion is side-effect free**: `repl_completion_candidates` reads only stored
  environment pairs, builtin vars, module attrs/env, class MRO attrs and instance attrs plus a
  curated builtin-type method table; it never calls `get_attr`, descriptors, properties or
  `__getattr__`. Token start is the byte offset of the identifier being completed; candidates are
  sorted and deduplicated; leading-underscore names are hidden unless the token starts with `_`.
  (c) **Raw-mode lifetime**: raw mode is requested only when stdin and stderr are TTYs and only
  for one `read_line_editor` call; bracketed paste is enabled/disabled around the line; the
  linear `std.os.Fd` from `from_raw(0)` is always consumed by `into_raw` after `Tty.restore`; all
  structured exits restore the saved `TtyMode`; evaluation and Python `input()` always run with
  canonical terminal flags. Fallback on raw-mode failure or non-TTY streams uses canonical OS
  editing without emitting ANSI sequences.
  (d) **Streaming pump**: `Vm.io` is `.Capture` for embedded/cloned/placeholder VMs and `.Stream`
  only after `vm_install_stream`; `IoClient` keeps a persistent reply sink so reply channels stay
  open across requests; request/reply sends share and release sink references, and closed/full
  sends drop linear request sinks via `io_drop_request`; the pump is a scoped `PoolTasks` fork
  joined after sending `Shutdown`; `vm_dispose`/`drop_vm` drop the VM I/O client exactly once.
  Every `vm.out`/`vm.err_out` write goes through `vm_write_out`/`vm_write_err`, so stream mode
  preserves per-write ordering and Capture mode preserves `Outcome`/`ReplResult` buffers.
  (e) **Shared stdin**: the pump owns the only stdin read-ahead buffer; `ReadLine` consumes one
  newline-terminated line (or EOF remainder), `ReadSome` returns raw bytes up to the requested
  count (one byte for editor keys, preserving UTF-8 across requests), and `ReadAll` drains to EOF.
  REPL code lines and Python `input()`/`sys.stdin.*` use the same buffer, so each consumes what
  the other leaves; `input()` writes its prompt and awaits the pump write acknowledgement before
  issuing the blocking read.
  (f) **Tracebacks and dynamic programs**: `Program.stmt_files`/`Program.files` map each statement
  to its parse file; `Vm.frames` is pushed/popped in fast/generic calls, generators and dynamic
  module frames, and the innermost `exec_block`/`gen_resume` captures the frame snapshot into
  `PyErr.trace` once (outer catches preserve it). Formatters render every frame in stack order and
  syntax diagnostics render the source line with a caret at the 1-based token column (end of line
  for EOF-style errors). Dynamic `eval`/`exec` clones an aligned program, maintains an incremental
  root snapshot for cross-entry calls, and uses a child function frame with the caller chain for
  no-dict evaluation/execution inside functions (assignments stay local), env 0 for module-level
  `exec`, and copy-in/copy-out only for explicit dicts.
  (g) **Interrupts**: `Interrupts.take`/`clear` default to `Off`; the interactive `Watch` layer
  owns a linear `SignalWatcher` closed exactly once on the REPL thread; `vm_tick` polls only when
  `interrupts_armed`, on the main thread id, every 256 steps/first step, raising an ordinary
  `KeyboardInterrupt` `PyErr`; arm/disarm brackets each entry execution and stale interrupts are
  cleared on session start and entry acceptance. Long builtins call `vm_poll_builtin` (deadlines
  and interrupts) at checkpoints; `time.sleep`/thread-yield polls once per millisecond, sorts and
  collection loops throttle via `vm_builtin_tick`/counter checks; network connect/accept/recv,
  file opens/reads and FIFO writes use nonblocking loops with `WouldBlock` backoff; `io_request_vm`
  waits on replies in
  10 ms slices, sets the shared cancellation flag on interrupt and fails after a `Cancelled` reply.
  CLI script/batch and the initial `-i` block share `run_program_streamed`/`repl_loop_with_initial`,
  and embedded capture runs automatically preload ambient host `Stdio` when stdin is not a TTY
  (explicit `run_*_with_input` overrides). Raw editing renders through `/dev/tty` when stderr is
  redirected, and CLI script/batch runs are wrapped in `Interrupts.Watch` with the VM armed.
  Verified by 84 Blood tests, 50 pipe scenarios, 7 PTY checks, and the oracle/CPython suites.
