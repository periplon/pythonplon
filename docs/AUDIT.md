# Independent Audit — pythonplon

**Reviewer:** independent senior review (hexagonal architecture, SOLID, Python semantics, Blood ownership/runtime model)
**Audit snapshot:** `932a5f4` ("fix: audit-driven edge-case fixes … + formal proofs doc"), 2026-12-28 ~19:00.
`./pythonplon` was rebuilt from this commit and every open finding below was reproduced against that binary and the matching source lines.
**Note on moving target:** the working tree advanced during the audit (commit `932a5f4` landed mid-review and fixed ~15 previously observed defects; see §2.1). Findings still marked Critical/High were re-verified *after* that commit; line numbers refer to `932a5f4`.

---

## 1. Executive summary and verdict

pythonplon is an unusually ambitious and well-organised project for its size: a ~15k-line Python 3 interpreter in Blood with a genuinely pure domain, a working differential oracle, competitive performance on the measured kernels, and an embedding API that compiles and runs from another Blood package.

**Verdict: strong engineering foundation, not yet safe to ship as a general embeddable interpreter for untrusted code.**

- **Architecture: good.** The dependency rule holds in practice (verified: no `std.sys` in `domain/`, `application/` or `ports/`; only adapters use `Fs`/`Stdio`). ADRs and module boundaries are sensible. Weak points are module sprawl in `builtins`/`format`/`attr`, duplicated class-id knowledge, and a leaky application→domain-internals seam.
- **Conformance: credible but bounded.** Gates are green (41/41 unit tests, 33/35 differential files, ~2282 checks), failures are honestly documented, and the corpus is a real gate — but it is blind to boundary/robustness semantics, which is where the serious bugs live.
- **Robustness: not acceptable yet for embedding.** Two classes of **host-crashing** inputs remain: uncatchable Blood integer-overflow traps (`blood trap`, exit 101) reachable from ordinary Python expressions, and native stack overflow (`SIGSEGV`, exit 139) from deeply nested source or cyclic containers. Both directly contradict `ARCHITECTURE.md` ("No panics on valid or invalid user programs") and `docs/EMBEDDING.md` ("never traps on user program errors").
- **Correctness: broad happy path, uneven edges.** NaN identity/lookup is broken, equal int/float values can have different hashes (corrupting dict/set lookups), and a long tail of Python semantics diverges silently (augmented assignment double-evaluates targets, ignored keyword arguments, `round`/`pow`/`%`/`format` edge cases, etc.).
- **Embedding API: usable skeleton, not finished.** Works with no capabilities (verified in a separate workspace host), but runtime errors carry no file/line, `filename` is effectively unused for runtime errors, `sys.exit(n)` emits `SystemExit: n` to `stderr` contrary to the documented contract, `globals` leaks `__name__`/`__file__`/inputs and drops big ints/`None`, the documented dependency workflow fails without an extra `workspace.blood`, and there is no fuel/timeout/memory control.
- **Documentation: honest but drifting.** `docs/formal/PROOFS.md` is a serious paper-proof document with an explicit "not machine-checked" disclaimer and an honest defect list — good. But several docs make claims the code does not satisfy, the lint count is stale (19 vs 17), the package entry in `package.blood` is wrong, and some code anchors in `PROOFS.md` are off by 10–100 lines.

---

## 2. Gates verified (from repo root)

| Gate | Command | Result |
|---|---|---|
| Unit tests | `BLOOD_NO_VERDICT_CACHE=1 blood test` | `ok listed=0 picked=41 executed=41 passed=41 failed=0 skipped=0 refused=0` |
| Type/ownership | `blood check` | `ok: check` |
| Lint | `blood lint` | 0 errors, 0 warnings, **17 advice items** (docs still say 19; see M7) |
| Differential oracle | `python3 tests/tools/oracle.py --bin ./pythonplon` | `files_passed=33 files_failed=2 files_total=35 checks~2282`; failures are `t3_generators.py` (`RuntimeError: generators are not supported yet`) and `t3_context_managers.py` (`ModuleNotFoundError: No module named 'contextlib'`) |
| Benchmarks | `python3 bench/run_bench.py --runs 1` | Reproduced (see §5): fib 2.6–2.7x, sum 1.7x, list 1.2x, dict 1.0–1.3x, str 0.7x, class 2.0x, sort 1.9x; `SUMMARY outputs match` |
| Build (working namespace) | `blood build pythonplon.cli.main -o /tmp/pp_cli_test` | ok |
| Build (package `entry`) | `blood build pythonplon.adapters.cli.main -o /tmp/x` | **error: expected exactly one build entry: pythonplon.adapters.cli.main** (H4) |
| Embedding demo | `blood run pythonplon.examples.embed_demo.main` | `Total: 120.00` / `host saw last_total == 120.0` (matches docs) |
| Embedding host | compiled a temporary host package depending on `pythonplon` in a temp workspace | builds and runs with `needs { std.sys.Stdio }` only; produced direct evidence for H3 (below) |

### 2.1 Defects fixed during the audit (commit `932a5f4`, verified fixed)

To avoid attributing resolved issues to the current code: chained-comparison short-circuit; non-ASCII f-string literals; big hex/octal/binary literals and `int(s, base)` overflow paths; `abs(-2**63)`; BigInt `.bit_length()/.bit_count()/.real/.imag`; `pow(2, 3, -5)` sign; `slice_bounds` clamping for reversed empty slices (fixes `a[3:1] = [9]` duplication); `str.splitlines()` CRLF; `frozenset.add` mutation via unbound class method; exact mixed int/float comparison (`2**53+1 == float(2**53)` now `False`; `10**400 == inf` now `False`); static `global`/`nonlocal` collection; `del` of unbound local; `math.comb`/`math.perm`/`math.gcd` big results; `format` width overflow (now `ValueError: format width too large`); `len(range(10, 0, -2**63))`. All verified with the new binary.

---

## 3. Strengths

1. **Hexagonal dependency rule is real.** `grep` confirms `std.sys.{Fs,Stdio,Env}` appears only under `src/adapters/`; `domain/`, `application/` and `ports/` are pure. The application layer has no `needs` clause, and an external host compiled and called `pythonplon.app.run_embedded`/`run_source` with only `std.sys.Stdio`.
2. **Good value model for Blood.** `Value` as a `Copy` tagged union indexing typed arenas on `Vm` (ADR 0002) is a clean fit for affine ownership; Python aliasing/mutation fall out naturally; AST arena + `Program` borrow (ADR 0003) avoids cloning tree nodes.
3. **Error-as-value discipline.** `fails { PyErr }` is used consistently across lexer/parser/eval/call/builtins; `try/except/else/finally`, chaining, custom exceptions, descriptors/properties, C3 MRO, metaclasses, bytes/bytearray, math module and 2282 differential checks actually work. The oracle corpus is a real, reproducible gate, and the two failures are genuine documented feature gaps, not incidental breakage.
4. **Performance is respectable and evidence-driven.** Dict hash index + fast paths bring all measured kernels to 0.7x–2.7x of CPython 3.9 and reproduce the documented table within noise; the benchmark harness checks output identity.
5. **Embedding core works.** No init, no services, per-call isolated `Vm`, captured stdout/stderr, scalar bindings in/out, and the documented example matches output. Pure functions returning values are a nice API shape.
6. **Documentation culture is unusually good.** ADRs, EMBEDDING.md, CONFORMANCE.md with measured before/after numbers, and a newly added `docs/formal/PROOFS.md` with explicit "no machine-checked proof" honesty and a defect catalogue (§3.10). `blood lint` is clean; comments are generally useful.
7. **Active, disciplined maintenance.** The mid-audit commit addressed many edge cases and re-ran gates; the repo's test/oracle/bench commands all work as documented (except the entry name noted in H4).

---

## 4. Findings by severity

Line numbers refer to commit `932a5f4`. Evidence is from the shipped `./pythonplon` unless stated.

### Critical

#### C1. Uncatchable Blood integer-overflow traps (process abort, exit 101) from ordinary Python expressions

Blood traps on checked `i64` overflow outside `@overflow(wrap)`. Several domain paths still do unchecked `i64` arithmetic on user-controlled values. A trap kills the process; it is not a Python exception and cannot be caught by `try/except` or by the embedding host. This violates the "no panics / never traps" guarantees in `ARCHITECTURE.md` and `docs/EMBEDDING.md`.

| Trigger (verified) | Output / line |
|---|---|
| `[1,2,3][::2**63-1]`, `[1,2,3][::-2**63]`, `'hello'[::2**63-1]` | `blood trap: integer_overflow in …slice_bounds at src/domain/attr.blood:773` / `:775` |
| `for x in range(0, 2**63-1, 2**62): …` | `blood trap: integer_overflow in …py_next at src/domain/iter.blood:184` (`cur + step`) |
| `format(1.0, '.99999999999999999999f')` | `blood trap: integer_overflow in …format_value at src/domain/format.blood:451` (precision parse) |
| `'%99999999999999999999d' % 1` (and percent precision at `format.blood:940`) | `blood trap: integer_overflow in …str_percent_format at src/domain/format.blood:932` |
| `pow(2, 3, -2**63)` | `blood trap: integer_overflow in …mod_pow at src/domain/builtins.blood:758` (`- md`) |
| Range slicing / reversed arithmetic (`attr.blood:794-796`): `r.step * step`, `start * r.step`, `new_start + count * new_step` | unchecked i64 products with user slice values; same class of trap (e.g. `range(0, 10, 2**62)[::2]`) |

Notes:
- The `format` width path now returns `ValueError: format width too large` (`format.blood:440`), but precision and the entire `%` formatter were missed, and there is no cap on precision-driven allocation even below the overflow limit.
- `range_len` (`ops.blood:67-74`) was rewritten with wrapping `u64` math to avoid its trap, but `len()` casts the `u64` result back to `i64` at `builtins.blood:35` (`.Int(n.to_i64())`), so `len(range(-2**63, 2**63-1))` now returns **-1** instead of CPython's `OverflowError` (see M2).
- All of these are one root cause: arithmetic on externally supplied values is assumed to fit `i64` without checked/saturating helpers. A `py_len`/`py_index` "checked" discipline (or promoting to BigInt) would close the class.

#### C2. Native stack overflow (`SIGSEGV`, exit 139) from deeply nested source and cyclic containers

Only Python function calls are depth-limited (`vm.max_depth = 900`, `call.blood:6-18`; `vm.blood:191`). The parser, evaluator and structural traversals recurse natively with no guard:

- **Deeply nested expressions/blocks:** `print(` + 3,000 nested `(` + `1` + `))` → `blood crash: SIGSEGV (signal 11) (possible stack overflow)`. A 20,000-term `1+1+…+1` also SIGSEGVs, as does 5,000 nested parens/lists. `parse_source` (`parser.blood:58`), expression parsers (`parser.blood:678, 983, 1027`), `eval_expr` (`eval.blood:987`) and `exec_block`/`exec_stmt` have no depth counter. CPython rejects this with `SyntaxError: too many nested parentheses` / handles long chains iteratively.
- **Cyclic containers:** `a=[]; a.append(a); repr(a)` → SIGSEGV in `list_repr`/`py_repr` (`format.blood:200-245`; `tuple_repr`/`dict_repr`/`set_repr` likewise). `a=[]; a.append(a); b=[]; b.append(b); a==b` → SIGSEGV in `list_eq`/`py_eq` (`ops.blood:335+`). CPython prints `[[...]]` and (for equality) raises `RecursionError` or returns via guarded recursion.
- **Other unguarded recursions:** `is_subclass` (`vm.blood`), `mro_best` (`attr.blood:135`), `env_get`/`env_delete` scope chains, `comp_collect` for deeply nested comprehensions, and `py_eq`/`py_repr` over long linked structures.

For an embeddable interpreter, these are host-process crashes triggered by untrusted source. This is the single largest gap between the documented contract and the implementation.

### High

#### H1. NaN identity and lookup semantics are broken

`py_eq` (`ops.blood:257`) compares floats by value and has no identity shortcut; `dict_find`/`set_index`/`py_contains` (`attr.blood:24-40,113-121`; `ops.blood:690+`) also compare with `py_eq` only, never checking that the two `Value`s are the same object first.

Verified:
```python
x = float('nan')
x is x                 # False  (CPython True; values_identical compares x == y)
x in [x]               # False  (CPython True)
d = {x: 1}; x in d     # False  (CPython True); d[x] raises KeyError
```
`is` on floats uses numeric equality (`ops.blood:611-616`), so `nan is nan` is false, `x is x` is false, and two equal-but-distinct floats are `is`-identical. Dict/set lookup must first check `values_identical` (as CPython does) before calling `__eq__`/value comparison. Also `1.5 is 1.6` is false only because `==` differs, while `id(1.5) == id(1.6)` is true (see L4).

#### H2. Equal int/float values have different hashes — dict/set corruption

After the `932a5f4` exact-equality fix, `int(1e300) == 1e300` is `True`, but:
- `py_hash` hashes `.Big` as **only the lowest limb** (`b.limbs[0]`, `ops.blood:1322-1325`) and `.Float` as `x.to_i64()` (`ops.blood:1327`), which saturates to `i64::MAX` for large magnitudes.
- Verified: `b = int(1e300); b == 1e300 → True`, `hash(b) == hash(1e300) → False`, `{b: 'x'}.get(1e300) → None`.
- The equal-value/equal-hash invariant is also broken for tuples containing such values, and hash collisions for huge floats (`hash(1e300) == hash(1e400) == i64::MAX`) degrade dicts.

This is a fundamental Python data-model invariant; it needs one numeric hash function shared by int/bigint/float (e.g., integer reduction mod 2^61−1; float hashed via its exact integer ratio, with dedicated handling for ±inf/NaN/±0.0). `py_hash` also returns `-1` for `-1` (CPython maps to `-2`) and gives all user instances without `__hash__` their class id.

#### H3. Embedding diagnostics, `sys.exit` and CLI stderr contract are broken

Direct evidence from a temporary host compiled against `932a5f4`:
```
exit3 code=3 stdout=[x\n] stderr=[SystemExit: 3\n]
globals count=4
  global __name__
  global __file__
  global s
  global keep
err code=1 stderr=[ZeroDivisionError: division by zero\n]
syn code=1 stderr=[  File "my_script.py", line 2\nSyntaxError: unexpected EOF while parsing\n]
```
- **Runtime errors carry no file or line at all.** `make_err` (`vm.blood:806`) and `err_from_instance` always set `line: 0`; AST nodes do carry `.line` but `assign_target` explicitly discards it (`let _ = line`, `eval.blood:735-736`; similar in `load_target`). `format_uncaught` (`interpreter.blood:125-138`) emits a `File "<string>", line …` header only when `e.line > 0`, and hardcodes `<string>` instead of `filename` (line 129). So `filename` is used for `__file__` and syntax errors, **not** for runtime errors, contradicting `docs/EMBEDDING.md:37`.
- **`sys.exit(n)` writes `SystemExit: n` to `stderr`.** `run_with_bindings` treats it as an uncaught exception and calls `format_uncaught` (`interpreter.blood:66-82`), contradicting EMBEDDING.md ("`sys.exit(n)`: exit_code == n & 0xFF, no traceback"). `sys.exit(2**70)` exits 1 with the message `SystemExit: int`.
- **CLI double newline:** `cli.blood:22,37` call `eprintln(o.stderr)` on a string that already ends in `\n`, producing a blank line after every error (`od -c` confirmed `\n\n`). `std.sys.Stdio` should write the captured bytes as-is.
- **Globals bridge:** `extract_globals` (`interpreter.blood:105-123`) walks `vm.envs[0].vars` raw, so it returns internal `__name__`/`__file__` and echoes host-injected bindings; it silently drops `Big` ints and `None`/`bytes`/containers. EMBEDDING.md's "scalar module globals" description is misleading.
- **Syntax-error path is the only one that reports `filename` correctly** (`interpreter.blood:43-51`), which is good.

#### H4. Embedding packaging and dependency workflow are broken as documented

- `package.blood:3` declares `entry: "pythonplon.adapters.cli.main"`, but no such symbol exists — the CLI namespace is `pythonplon.cli` (`src/adapters/cli.blood:3`). `blood build pythonplon.adapters.cli.main` fails with `error: expected exactly one build entry`; `AGENTS.md:9` repeats the broken command. `README.md:9,97` and `docs/CONFORMANCE.md:132` use the working `pythonplon.cli.main`. Either rename the namespace/file layout or fix the manifest and AGENTS.
- `docs/EMBEDDING.md`'s "Using pythonplon from another package" shows only a `deps: [Dep { name: "pythonplon", source: .Path { path: "../pythonplon" } }]` manifest. Building such a host outside an existing workspace fails:
  `error: package.blood: dependency 'pythonplon' at '…/pythonplon' does not resolve to a workspace member; declare both packages in a workspace at their common ancestor`.
  The docs never mention that a `workspace.blood` listing both members is required. Adding one makes the host build and run (verified).
- No automated test builds an external host package; all 8 embedding tests live in the same package (`interpreter_tests.blood`), so packaging regressions are invisible.

#### H5. Unbounded resource use and iteration-mutation hangs (no way for an embedder to bound execution)

- **Mutation during iteration hangs or diverges:** `s={1,2,3}; for x in s: s.add(x+10)` loops forever because set iteration is index-based over a growing `Vec` (`iter.blood:163-173`); CPython raises `RuntimeError: Set changed size during iteration`. Dict iteration (`iter.blood:126-149`) similarly does not detect size changes (it can skip/repeat or return `.None` keys). A 3-line program can hang an embedding host indefinitely.
- **Unbounded allocations from user input:** `format('x', <huge width>)` is now capped at 1,000,000, but precision/`%` widths are not; `'x'.center(10**9)` allocated ~1 GB in our probe; `'a' * 10**9`, `[0] * (10**9)`, `bytes(10**9)`, `range` lengths near `2**63`, and `big_pow(2, 10**18)` all attempt unbounded allocation/loops. Some are inherent to Python, but embedders need limits.
- **No execution budget or cancellation:** `while True: pass` hangs `run_embedded` forever. There is no `max_steps`/fuel, timeout, allocation cap, or host interrupt hook; the only limit is `max_depth = 900` for Python calls (`vm.blood:191`). For an "embeddable interpreter" processing untrusted scripts this is a missing control surface, not merely a limitation.

### Medium

#### M1. Evaluator / scoping semantics still diverge

Verified on `932a5f4` unless noted:
- **Augmented assignment evaluates the target base/index twice:** `a=[0]; def idx(): calls.append(1); return 0; a[idx()] += 1` records 2 calls (CPython 1). `aug_assign` (`eval.blood:901-985`) calls `load_target` then `assign_target`, both re-evaluating `.Subscript`/`.Attr` object and index (`eval.blood:704-765`). Same for `obj.attr += 1` and `d[k()] += 1`. (Now listed as a remaining limitation in CONFORMANCE §6, but it is a real semantic bug.)
- **Module-level `return`/`break`/`continue` are silently accepted:** `print('before'); return 1; print('after')` prints `before` and exits 0; `run_source` discards the returned `Flow` (`eval.blood:29-31`, `interpreter.blood:66-68`). CPython rejects at parse/compile time. Similarly `class A: break` reports the misleading `SyntaxError: 'return' outside function` (`eval.blood:398`).
- **Walrus targets not statically local:** `scan_assigned` (`eval.blood:227-265`) omits `.NamedExpr`, so `y=10; def f(): print(y); (y:=5)` prints `10` instead of `UnboundLocalError`; nested comprehension walrus `[[(z:=x) for x in [1]] for _ in [1]]; print(z)` raises `NameError` (CPython 1) because `.NamedExpr` skips only one env level (`eval.blood:1182-1185`). (Documented in CONFORMANCE §6, still a bug.)
- **Positional-only parameters are not enforced:** `def f(a, /, b): return (a,b); f(a=1, b=2)` returns `(1,2)`; CPython raises `TypeError`. `parse_params` (`parser.blood:550`) discards `/` (also noted in PROOFS I3 caveats).
- **Duplicate `**` keyword keys silently overwrite:** `def f(a, **kw): return kw; f(1, **{'x':1}, **{'x':2})` returns `{'x': 2}`; CPython raises `TypeError: got multiple values for keyword argument 'x'`. `eval_call` (`eval.blood:1237+`) and `call_function` (`call.blood:104-126`) never detect collisions within `kw_extra`.
- **`nonlocal` at module-level function with no binding** parses and runs silently (`nonlocal` validation only happens on assignment/read). Minor.
- `global`/`nonlocal` now static per commit `932a5f4` (verified `x=2`), and `del` no longer walks parent frames (verified `UnboundLocalError`) — keep those.

#### M2. Builtins / numeric library gaps (wrong results or wrong exception types)

All verified:
- **`len()` of a huge range is negative:** `len(range(-2**63, 2**63-1)) == -1` (CPython raises `OverflowError: Python int too large to convert to C ssize_t`). `builtins.blood:30-35` casts `u64` from `range_len` via `.to_i64()`. Range lengths > `i64::MAX` also feed `slice_bounds`/indexing.
- **`round` on BigInt ignores `nd`:** `round(123456789012345678901, -1)` returns the input unchanged (`builtins.blood:650-656` returns `v` immediately for `.Big`); `round(5, -20)` raises `OverflowError: power of ten too large` (CPython 0); `round(1.0, -400)` returns `nan` (CPython 0.0) because `10**400 → inf`, `0 * inf = NaN` (`builtins.blood:687-691`). `round` also ignores keyword `number`.
- **3-argument `pow` is i64-only:** `pow(2, 10**30, 7)` raises `TypeError: pow() 3rd argument not allowed unless all arguments are integers`; `pow(2, 3, -2**63)` traps (C1). `math.lcm(2**62*3, 2**62*5)` raises `TypeError: lcm() takes integer arguments` (`builtins.blood:1361`) because `math_lcm` (like `gcd`/`comb`/`perm` input parsing) uses `as_int`.
- **Big exponent operands fall back to empty results:** `[1] * (2**70)` and `'a' * (2**70)` return `[]`/`''` because `is_intlike` accepts `.Big` but `as_int(b) ?? 0` maps `None` to 0 (`ops.blood:837-844, 991-1009`). CPython raises `OverflowError`/`MemoryError`.
- **`0.0 ** -1` returns `inf`** instead of `ZeroDivisionError: 0.0 cannot be raised to a negative power` (`ops.blood:1138-1160`, `.Pow` branch has no zero-base negative-exponent check).
- **`range` rejects big integers and `__index__` objects:** `range(10**30)`, `range(I(), 3)` raise `TypeError` (`builtins.blood:188-199` uses `as_int` instead of the existing `range_int`; `attr.blood:725` `py_index` has no `__index__` fallback, so `[10,20][I()]` also fails).
- **`bytes` membership exception type:** `300 in b'abc'` raises `TypeError` (CPython `ValueError: byte must be in range(0, 256)`) (`ops.blood:728-738`).
- **`math.expm` is exposed as a bogus alias of `expm1`:** `modules.blood:71-72` registers `"expm1"` and `"expm"` both pointing to `.MathExpm`; Python's `math` has no `expm`. (`hasattr(math, 'expm') → True`.)
- **`id()` collisions:** `id(1.5) == id(1.6)` is true (`value_identity` converts floats with `x.to_i64()`, `builtins.blood:609-636`); all builtins share one id.
- **`print(file=...)` silently ignored:** `builtin_print` (`builtins.blood:158-171`) only reads `sep`/`end`; `print('x', file=anything)` writes to captured stdout and succeeds, which silently misroutes output in embedded code. `sys.stderr` is absent (documented sys subset), so this mostly masks host intent.
- **`sum(..., start=10)` and `enumerate('ab', start=5)` silently ignore keyword arguments:** `builtin_sum` (`builtins.blood:257-268`) and `builtin_enumerate` (`builtins.blood:356-369`) read only positional args and discard `kwargs`. Results are silently wrong (`3` instead of `13`; indices start at 0).
- `min(1, 2, default=0)` returns 1 instead of `TypeError`; `chr(0xD800)` yields U+FFFD; `math.factorial(10**9)` has no guard (documented perf/resource class); `int(bytes_big)` still raises `OverflowError` on large byte strings (`ctor_int` bytes branch uses `parse_py_int` i64 only, `builtins.blood:1747-1752`), unlike `int(str_big)`.

#### M3. Formatting / `%` / `str.format` conformance gaps

Beyond the C1 traps:
- **`%` formatting with a dict:** `'%s' % {'a': 1}` raises `TypeError: not enough arguments for format string` (CPython formats the dict). `str_percent_format` sets `args = []` whenever `arg is .Dict` (`format.blood:894-899`), even when the format has no `%(key)` field.
- **Extra arguments ignored:** `'%s' % (1, 2)` returns `'1'`; CPython raises `TypeError: not all arguments converted during string formatting`.
- **`%d` on floats:** `'%d' % 3.9` raises `TypeError`; CPython truncates to `3`.
- **`%c` range not checked:** `'%c' % -1` and `'%c' % 1114112` produce U+FFFD because `n.to_u32()` wraps (`format.blood:1012-1013`); CPython raises `OverflowError: %c arg not in range(0x110000)`.
- **`%a` unsupported** (`ValueError: unsupported format character '97'`); bytes `%` formatting unsupported (`TypeError`).
- **`str.format` / `format()` spec:** `format(float('inf'), 'F')` returns `'inf'` (CPython `'INF'`); `format(100.0, '#g')` returns `'100'` (CPython `'100.000'` — `alt` is ignored in `format_float`, `format.blood:590-592`); `format(1, 'q')` reports `Unknown format code '113'` (numeric byte) instead of `'q'` (`format_int`, `format.blood:511`; `format_big` uses the char); integer precision is ignored (`let _ = precision`, `format.blood:500`); nan/inf zero-pad/align details differ; `format` field mixing/auto-number validation absent.
- **f-string nested format specs rejected:** `f'{3:>{2}}'` raises `SyntaxError: nested replacement fields in format specifier are not supported` (`parser.blood:1412+`), while `'{:{}{}}'.format(...)` works. Undocumented in README/EMBEDDING (only in parser code/PROOFS caveat). f-string sub-expression errors report line 1 regardless of surrounding line (verified; documented in CONFORMANCE §6).

#### M4. Performance and scaling risks

- **Sets are O(n) linear-scan lists.** `set_index` scans the whole `Vec` (`attr.blood:113-121`), and `set_add` calls it, making set construction O(n²); `py_contains` also linearly scans sets and dicts (`ops.blood:690+`, `.Set`/`.Dict` arms) instead of hashing. Measured: 2,000 inserts 19.7 ms vs 4,000 inserts 63.0 ms (~3.2x for 2x n; CPython 17.7→13.8 ms). ADR 0002 and README advertise hash-indexed dicts but not sets; the asymmetry is undocumented and untested. The benchmark suite has no set/bigint/string-index kernel.
- **String iteration and indexing clone the whole string per element.** `py_next` `.Str` calls `str_content(vm, sid)` on every step (`iter.blood:102`), and `subscript_str` does the same (`attr.blood:854`); iterating or indexing a length-N string is O(N²) byte copies. `str_content` is a cloning accessor used pervasively (e.g. `vm.funcs[fid].params.clone()` per call in `call_function`, `vm.envs[...].vars.clone()` in `env_get`/`super`, class attr clones in `lookup_class_attr`).
- **Other complexity hotspots:** `dict_delete` clones all entries and rebuilds the entire hash index (`attr.blood:91-111`); `list.pop/insert/remove` copy the whole list; `big_divmod_abs` is O(bits²) with per-bit vector clones and `big_set_bit` growing one limb at a time without `reserve` (`bigint.blood:110-116`, lint advice `while_push_grow`); `big_to_str` does repeated O(n) division; `math_factorial` multiplies sequentially; `rsplit` repeatedly slices a prefix (`methods_str.blood:556+`).
- The measured kernels still look good because they avoid sets, string indexing, and big arithmetic. Fixes are localized and high-leverage.

#### M5. Architecture / SOLID / clean-code findings

**Solid:** dependency rule and purity (§3); ADRs; `Value`/arena model; error-as-value; `SourceLoader` is narrow (single method). **Weak:**
- **SRP / module size:** `builtins.blood` (1966 lines) mixes builtin dispatch, `print`, numeric math module, class constructors, int parsing, descriptor ctors, `super`; `attr.blood` (1105) mixes dict/set storage, MRO, attribute protocol, slicing, subscripts; `format.blood` (1029) mixes repr, float formatting, format mini-language, `str.format`, printf; `methods_coll.blood` (580) mixes list/tuple/dict/set/int/float/object methods. Splitting by responsibility would make the found bugs much easier to localize and test.
- **Duplicated/fragile knowledge (OCP):** 84 `CLS_*` constants in `error.blood:10-94` must match the registration order in `vm.blood:236-322` (comment explicitly warns); adding a builtin class means editing `BuiltinId` (`value.blood`), `call_builtin` match (`builtins.blood:27-157`), method tables, `unbound_builtin_method`, `get_attr`, and a methods file. C3 MRO is implemented twice (`attr.blood:135` `mro_best`, `eval.blood:287` `mro_strict_check`); `fnv1a_bytes` duplicates `fnv1a_bytes_ref` (`ops.blood:1379`); `part_str`/`own_part`/`slice_chars`; `format_int`/`format_big`; `format_float`/`format_float_simple`; `format_percent_one` re-derives a format spec string.
- **Dead code / suppressed logic:** `instance_order`, `bool_order`, `overflow_int`, `fnv1a_bytes`, `set_from_iterable` have no callers (grep 1 reference each); no-op `try { … } catch { e => fail e }` in `call.blood:255-260` and `eval.blood:392-396`; `let _ = use_key`, `let _ = dcls`, `let _ = exec_result`, `let _ = line`, `let _ = going` (the last one sat directly on the chained-comparison bug). Lint advice (17 items) includes high-value issues: `format_percent_one` takes 5 positional bools, `format_int`/`format_int_value`/`append_plain`/`map_case`/`strip_str` take 2 positional bools (easy to transpose), `big_set_bit` grows without `reserve`, 3 `unused_fails`, 6 `needless_clone`, 2 `redundant_overflow_wrap`. Suppressing warnings with `let _` hid a real bug; fix the advice or allow-list with rationale.
- **Leaky boundaries / Interface Segregation:** `application/interpreter.blood` reaches directly into domain internals (`vm.argv`, `vm.out`, `vm.err_out`, `vm.envs[0].vars`, `vm_intern`, `env_define`, `str_content`; lines 53-64, 105-123). `Vm` is a public struct with ~30 fields and `vm.blood` exports 57 `pub fn`; there is no stable narrow facade separating "embedding API" from internal runtime plumbing, yet EMBEDDING.md advertises these internals as "advanced embedding". A host cannot extend the interpreter cleanly (custom builtins/modules/import hooks/print callbacks) without depending on these internals.
- **Dependency inversion at the port:** `ports/source_loader.blood:10` declares `pub service SourceLoader default pythonplon.adapters.loaders.SourceLoader.Live` — the inner port names the outer adapter as its default. Composition should live in an adapter/entry point (or the workspace), not in the port. Also `loaders.blood:6-8` collapses every `Fs` failure to `detail: "cannot read file"` (loses not-found vs permission errors), and the port is not used by the embedding API at all. `ARCHITECTURE.md:8,13` claims a REPL and a `Reporter` trait that do not exist.
- **Naming/UX:** `pythonplon.app` namespace lives in `src/application/` (fine), but `pythonplon.cli` vs `package.blood` `pythonplon.adapters.cli.main` is inconsistent (H4); `BuiltinId`'s derived `Show` leaks internal names (`repr(print)` → `<built-in function BuiltinId.Print>`, `print.__name__` → `BuiltinId.Print`; `format.blood:195-198`, `attr.blood:513`); `builtin_name` is a stub comment "good enough for diagnostics".

#### M6. Test coverage gaps

`blood test` is green but 41 tests cover only lexer (14 + 1 inline in `lexer.blood`), parser (17), embedding (8), and the demo (1). **Zero Blood unit tests** exist for `bigint`, `ops`, `format`, `attr`, `iter`, `vm`, `builtins`, `methods*`, `bytes_methods`, `call`, `modules` — every critical/high/medium bug above lives in those modules.

The oracle corpus (~2282 checks) is strong on happy-path semantics but blind to the failure modes found here: no `2**63` range/slice boundaries, no cyclic containers, no NaN identity/lookup, no int/float hash consistency, no chained-comparison side effects, no format width/precision overflow, no non-ASCII f-strings at the time of writing, no `sum(..., start=)`/`enumerate(..., start=)`, no mutation-during-iteration, no `aug_assign` side-effect counts, no `0.0 ** -1`, no `round` Big/negative nd, no `%` mapping/dict/extra-args. `tests/tools/oracle.py` also compares stdout/exit status only — it does not assert that stderr is clean/traceback-free or that the runner did not trap (a trap exits non-zero, so file fails, which is good, but no dedicated crash-regression corpus exists).

Embedding tests (`interpreter_tests.blood`, 8 tests) omit: runtime error filename/line, `sys.exit` stderr/exit code/string/big argument, globals filtering and types (bigint/None/bytes), syntax-error filename, partial globals on exception, binding overwrite, reentrancy/isolation, argv for `run_string`, external-package build test. `blood test` does not fuzz; there is no property test for arithmetic/parser round-trips.

#### M7. Documentation drift and inaccuracies

- `docs/CONFORMANCE.md:12` says 19 lint advice items including `unmarked_copy`; current lint reports **17** and the RangeObj/SliceObj `Copy` fix landed in `ab416db`. The benchmark table is close but not exact (dict 1.3x documented vs 1.0x measured single-run; normal variance).
- `ARCHITECTURE.md:8,13` mentions a REPL and `Reporter` port — neither exists. The layout README itself says `cli.blood (argv, stdin? no, files, stdio, -c)`.
- `README.md:30` says "the full set of `str` methods": `translate`/`maketrans` are absent, `casefold`/`upper`/`lower`/`istitle` are ASCII/common-range approximations, and `bytes %` is unsupported. Phrase as "the implemented method set" or list exclusions.
- `docs/EMBEDDING.md:37` says `filename` is used in error messages (only syntax errors); line 99 says the API "never traps on user program errors" (C1/C2); lines 88-105 dependency example needs a workspace; line 39 "scalar module globals" hides BigInt/None drops and internal/echoed globals; the example writes stderr to `write_out` (stdout) and `examples/embed_demo.blood:19` does the same.
- `AGENTS.md:9` builds the nonexistent `pythonplon.adapters.cli.main`; `package.blood:3` repeats it.
- `docs/formal/PROOFS.md` is a valuable, candid document (explicitly paper-only, §3.10 lists real defects), but (a) some code anchors are stale (e.g., it cites `interpreter.blood:12` for `run_source` which is at `:30`, `attr.blood:449-464` for `get_attr`/Big arm which is at `:311`/`:533`, `unbound_builtin_method` 192-202 vs actual 286-296); (b) the "no traps in core arithmetic" claim is scoped to helpers and does not cover the library paths that trap (C1); (c) I1–I3 model parser/lexer termination but do not model native stack depth, and I7/I8 do not cover cyclic values or mutation-during-iteration; (d) §3.10 still lists items fixed in `932a5f4` (chained comparison, f-string UTF-8, big literals, abs, Big attrs, etc.) without a resolution column — consider marking them fixed with commit references.
- PROOFS.md was untracked at the start of the audit and committed in `932a5f4`; ensure the formal doc stays in sync with code (link §3.10 items to tests).

---

### Low

- **L1 Error-message / diagnostic polish:** `parser.blood:34-38` `expect` always says `invalid syntax` with no expected token; `eval.blood:398` class-body `break` says `'return' outside function`; `builtins.blood:511` format unknown code prints numeric byte; `sys.exit(2**70)` prints `SystemExit: int` and exits 1; `format_uncaught` could include the exception class name for uncaught non-syntax errors with line; `loaders.blood` discards Fs error detail; `demo` writes stderr to stdout.
- **L2 Dead code / lint advice:** listed in M5 (`instance_order`, `bool_order`, `overflow_int`, `fnv1a_bytes`, `set_from_iterable`, no-op catches, `let _ =` suppressions, 17 lint advice items). `RangeObj`/`SliceObj` Copy annotation now clean.
- **L3 Unicode edge limits (documented):** `'ß'.upper() == 'ß'`, `'İ'.lower() == 'İ'`, `isprintable` only checks C0/DEL, `chr(0xD800)` → U+FFFD (CPython preserves surrogate), `str_repr` does not escape all non-printable Unicode categories. README documents partial Unicode tables; keep it explicit.
- **L4 Misc Python nits:** `hash(-1) == -1` (CPython -2); `id()` collisions for floats/builtins; `min(1,2,default=0)` accepted; `sys.argv[0]` for `-c` is `"<string>"` and extra args after `-c` are ignored (`cli.blood:15-24`); CLI usage exit 64 vs CPython 2; `dir(instance)` omits class attributes; internal `_set`/`_dict`/`_bytes` attributes are visible via attribute lookup on builtin instances (`attr.blood:321-325`); `bytes %` and `str.translate` absent; `dict` views equality/semantics mostly good; `import` of dotted modules unsupported (documented sys/math only); `sys.stderr` absent (documented).

---

## 5. Conformance assessment

- **Unit gates:** 41/41 pass uncached; parser/lexer/embedding tests are meaningful. Coverage of the runtime core is far too thin (M6).
- **Differential oracle:** 33/35 files, ~2282 checks. All t1 (15) and t2 (12) pass; 6/8 t3 pass. The two failures are exactly as documented:
  - `t3_generators.py`: `RuntimeError: generators are not supported yet` (no resumable frames; generator expressions are eagerly evaluated).
  - `t3_context_managers.py`: imports `contextlib` at line 2 (`ModuleNotFoundError`); the `with` protocol itself is implemented in `eval.blood:exec_with`. Note `contextlib.suppress` alone would not need generators — a partial `contextlib` could raise the file's pass count, but the core blocker for `contextmanager` is generators (ADR 0003).
- **Corpus limitations:** the corpus does not exercise boundary arithmetic, cycles, NaN identity, hash/equality invariants, format overflow, mutation during iteration, or compile-time/static checks. The serious defects found here are all outside its coverage. Add a dedicated `tests/conformance/t2_edge_semantics.py`/`t3_hostile_inputs.py` (with expected exit codes and no-crash assertions) so regressions are caught by the oracle, not only by review.
- **Honesty:** README/CONFORMANCE/PROOFS are candid about unsupported features and paper-only proofs; the problem is not overclaiming overall conformance so much as missing *robustness* claims that are asserted and violated (no panics, never traps, filename in errors, sys.exit no traceback).

---

## 6. Embedding-specific assessment and recommendations

**What works (verified with an external host in a temp workspace):**
- `pythonplon.app` needs no capabilities; host `main` only declared `std.sys.Stdio`.
- `run_source`/`run_string`/`run_embedded`/`run_with_bindings` signatures match EMBEDDING.md; returned `Outcome`/`EmbeddedOutcome` contain captured stdout/stderr and exit code.
- Syntax errors include `filename` and line (`  File "my_script.py", line 2`).
- Per-call `Vm` isolation means no global mutable state; two runs cannot leak Python globals into each other.
- Bindings inject scalars, scalar globals are returned (with caveats), argv works; the demo output matches docs.

**What an embedder will hit:**
1. **Host crashes on untrusted input** (C1/C2) — cannot be caught from Blood or Python. This alone blocks safe embedding.
2. **No runtime line/file in error output** (H3) — host logs show only `ZeroDivisionError: division by zero`; debugging user scripts from an embedding host is painful; `filename` is ignored by runtime errors.
3. **`sys.exit` contract mismatch** (H3) — hosts checking `stderr == ""` for exits will see `SystemExit: n`.
4. **Globals bridge is lossy/leaky** (H3) — big ints/`None`/bytes/containers vanish; `__name__`/`__file__` and inputs appear.
5. **No execution budget/limits** (H5) — untrusted code can hang or allocate unbounded memory; no fuel/timeout/cancel hook; only call depth 900.
6. **Packaging/dependency docs broken** (H4) — wrong `package.blood` entry, AGENTS broken, dependency example needs undocumented workspace.
7. **API expressiveness** — cannot pass callables/containers, cannot read non-scalar results, cannot reuse a `Vm` state across `run_*` calls (no persistent REPL-like session), no host-defined modules/builtins/import resolver, no print callback/streaming (large stdout buffered in one `str`), no stdout/stderr byte limit.
8. **Leaky internals** — `run_with_bindings` reaches into `Vm` fields; docs advertise `vm.out`/`env_define` internals as advanced API with no stability contract.

**Concrete recommendations (in priority order):**
1. **Make traps impossible from user input** (C1): introduce checked/saturating helpers in `ops` (`checked_add/sub/mul` or i128/`u64` math) and use them in `range_len`, `py_next` range branch, `slice_bounds` (`norm_stop - start + step - 1`, `-step`, `step > 0` overflow), range slicing, format width/precision and `%` width/precision (parse with early cap e.g. 1,000,000 and `ValueError`), `mod_pow`/`mod_inverse` with `i64::MIN` modulus, `math_lcm/gcd/comb/perm`. Add regression tests for every `2**63 ± 1` boundary. Consider a debug lint/CI grep for unchecked `i64` arithmetic on user-lengths.
2. **Eliminate host stack overflows** (C2): add `depth`/`max_expr_depth` to `Parser` (e.g., 200 like CPython's parser) and `Vm` (e.g., 1,000) checked in `parse_*`/`eval_expr`/`exec_block`/`py_repr`/`py_eq`/`is_subclass`/`mro_best`; return `SyntaxError: too many nested parentheses` / `RecursionError` as `PyErr`. For cyclic containers, thread a visited-container id stack through `py_repr`/`list_repr`/`dict_repr`/`py_eq`/`seq_order` and emit `[...]`/`{...}` / `RecursionError` like CPython. Fuzz the parser/eval with nested/cyclic inputs in `blood test`.
3. **Fix data-model invariants** (H1/H2): identity fast path (`values_identical`) before equality in `py_eq`/`dict_find`/`set_index`/`py_contains`; unify numeric hashing (`int`/`Big`/`Float`) so equal values hash equal and `±inf`/NaN/`±0.0` are handled; add property tests: for random values `a == b ⇒ hash(a) == hash(b)`, `x is x`, `x in [x]`, `{x:1}[x]`.
4. **Implement embedding diagnostics/exit contract** (H3): carry `line` in every `PyErr` (use AST `.line` in eval/call; store a small frame stack `(name, line)` on `Vm` for tracebacks); pass `Program.filename` into `format_uncaught` (remove `<string>` hardcode); special-case `SystemExit` in `run_with_bindings` (no stderr for int; message to stderr for str; `u8`/low byte for int/big int; exit 1 for non-int); fix CLI to write captured stderr verbatim (`write_err`/strip trailing newline). Add tests for each.
5. **Add resource limits to the embedding API** (H5): `Limits`/`VmConfig { max_steps, max_depth, max_output_bytes, max_format_width }` (defaults compatible with CLI or explicit opt-in); decrement fuel in `eval_expr`/`exec_stmt`/`py_next`; return a distinct `Outcome` error (`RuntimeError: execution limit exceeded` or a `limit` field) so hosts can run untrusted code safely; raise `RuntimeError` on dict/set size change during iteration; cap format precision/width, `str/list/tuple/bytes` repetition, and `bytes(n)`.
6. **Improve the globals API** (H3): add `Binding` variants `None`, `Bytes`, `BigInt` (string or `i128`), and optionally deep bounded `List`/`Tuple`/`Dict` or opaque handles; exclude `__name__`/`__file__`/host-injected bindings from returned globals (or return a `(name, Binding)` map with a documented flag); add a stateful `Session`/`Vm` facade (`run`, `set_global`, `get_global`, `take_output`) backed by a narrow domain API so hosts don't touch `Vm` fields; keep `run_*` one-shot as convenience.
7. **Fix packaging & add external-host test** (H4): change `package.blood:3` to `entry: "pythonplon.cli.main"` (or rename namespace/folder consistently), fix `AGENTS.md`, document/require `workspace.blood` (or ship a template/example host package and a `tests/embed_host` build test in CI), and make `examples/embed_demo.blood` print stderr to stderr.
8. **Expand embedding tests** (M6): error filename/line, sys.exit int/str/big, globals filtering/types, partial globals on exception, binding overwrite, argv for `-c`/`run_string`, syntax error line, isolation between runs, large output, limits.
9. **API extension hooks (later):** host-provided builtins/modules, custom `SourceLoader` for imports, print/stream callback, so embedders do not depend on `Vm` internals.

---

## 7. Performance assessment

- **Reproduced benchmark table (1 run, same machine):** fib 2.6–2.7x, sum_loop 1.7x, list 1.2x, dict 1.0–1.3x, str 0.7x, class 2.0x, sort 1.9x; `SUMMARY outputs match`. Matches docs within noise; the optimization rounds described in CONFORMANCE (hash-indexed dicts, fast paths, no-clone truthiness/length) clearly paid off.
- **Coverage bias:** kernels miss sets, string indexing/iteration, bigint arithmetic, exception-heavy code, attribute lookup on deep hierarchies, and comprehension-heavy code. The O(n²) set path and per-character string clone (M4) are not visible in the current suite; add kernels for `set` build/membership, `for c in s` over a 100k-char string, `s[i]` loop, big-int factorial/divmod, and `try/except` in a loop before claiming general performance.
- **Systemic cloning:** `get_cloned`/`str_content` accessors returning owned copies dominate domain code. Consider read-borrow helpers (`str_view`/callback or `with`-style borrow) for hot paths (`env_get`, `py_next .Str`, `subscript_str`, class attribute lookup, `call_function` param fetch); Blood's borrow checker makes this non-trivial, but the current clone-per-access pattern is the main structural cost.
- **Bigint:** schoolbook multiply/division is documented; `big_set_bit` should `reserve` (`bigint.blood:110-116`, lint advice); decimal conversion/divmod are quadratic; `big_to_f64` is O(limbs) and used for comparisons? (exact comparison fix may be slower—verify with benchmarks).
- **Startup/runtime memory:** arenas are append-only (documented); embedding hosts running many scripts in one process cannot reclaim memory because each `run_*` creates a new `Vm` that is dropped after the call (good for isolation) but there is no pooled/session mode to trade isolation for reuse; no output byte cap.

---

## 8. Formal proofs (`docs/formal/PROOFS.md`) assessment

- **Strengths:** explicitly states no Lean/Coq/Isabelle artifact; clearly separates `[Paper]`, `[Differential]`, `[Unit]`; defines models (Flow, environment, heap well-formedness, canonical BigInt) and proves I1–I9 with code anchors; §3.10 lists real deviations observed against CPython; §6.2 prioritizes fixes. This is far better than a rubber-stamp "formal verification" section.
- **Caveats for reviewers:** (1) proofs are relative to idealized helper semantics and assume i64 arithmetic does not trap; actual library paths did trap (C1) and the doc itself notes traps conditionally. (2) I1/I3 prove lexer/parser progress and AST well-formedness, not stack safety; C2 lies outside the model. (3) I7/I8 do not model cyclic values or mutation-during-iteration; H1/H2 data-model invariants are not stated. (4) Several code anchors are stale (interpreter.blood:12 vs 30; attr.blood:449-464 vs 311/533; unbound_builtin_method 192-202 vs 286-296). (5) §3.10 includes items fixed in `932a5f4` without resolution markers; update with commit/test links. (6) "Mechanized evidence" is tests only; no property/fuzz harness yet.

---

## 9. Documented limitations vs undiscovered gaps

### Documented (and verified accurate as limitations)
- `yield`/`yield from`/`send`/`throw`/`close`, resumable generators, generator expressions eager, `async`/`await`.
- `contextlib` absent (`t3_context_managers.py` fails at import).
- No complex numbers (`(-1.0)**0.5` → NaN).
- No `exec`/`eval`, `open`/file I/O, stdlib beyond `math`/`sys`.
- No GC / append-only arenas; recursion limit 900 for Python calls.
- Schoolbook BigInt performance; shift-count cap 1,000,000 bits (`ops.blood:1225`).
- Partial Unicode case/character tables; ASCII-only identifier rules.
- Paper proofs only; no machine-checked proofs.
- PROOFS §3.10 items (some now fixed) and CONFORMANCE §6 remaining list (aug-assign target re-eval, walrus pre-declaration, f-string relative lines, yield/contextlib, complex).
- `parse_params` ignores `/` (PROOFS I3 caveat) — though README doesn't mention it.

### Undiscovered / under-documented gaps found in this audit
| Gap | Evidence | Where |
|---|---|---|
| Uncatchable overflow traps remain (slice step, range iterator, format/% precision, `pow` negative `i64::MIN` modulus) | exit 101 `blood trap` | `attr.blood:773/775`; `iter.blood:184`; `format.blood:451,932,940`; `builtins.blood:758` |
| Native stack overflow SIGSEGV (nested source, long chains, cyclic repr/eq) | exit 139 / `blood crash: SIGSEGV` | parser/eval recursion; `format.blood:200-245`; `ops.blood:335-375` |
| NaN identity/lookup broken (`x is x`, `x in [x]`, `x in {x:1}`) | False/False/False | `ops.blood:257,611`; `attr.blood:24-40,113-121` |
| Equal int/float values different hashes → dict/set miss | `{int(1e300):'x'}.get(1e300)` None | `ops.blood:1318-1328` |
| Set/dict mutation during iteration hangs/diverges (no RuntimeError) | 3-line infinite loop | `iter.blood:126-173` |
| `len(range(...))` negative for length > i64::MAX | returns -1 | `builtins.blood:30-35`; `ops.blood:67-74` |
| Sets O(n) per op; string iteration/index clones full string per char | 2k→4k inserts 19.7→63.0ms | `attr.blood:113-121,854`; `iter.blood:102` |
| `sum(..., start=)`, `enumerate(..., start=)`, `print(file=)` kwargs silently ignored | wrong results | `builtins.blood:158-171,257-268,356-369` |
| Module-level `return`/`break` silently accepted | prints `before`, exits 0 | `eval.blood:29-31`; `interpreter.blood:66-68` |
| Aug-assign double-evaluates subscript/attribute targets | side effect count 2 | `eval.blood:704-765,901-985` |
| `round` Big ignores nd; `round(5,-20)`; `round(1.0,-400)` NaN | wrong result/exception | `builtins.blood:650-691` |
| 3-arg `pow`/`math.lcm` reject BigInt; `pow(2,3,-2**63)` traps | TypeError/trap | `builtins.blood:711-758,1361` |
| `0.0 ** -1` → inf; `[1]*(2**70)` → []; `300 in b'abc'` TypeError | wrong result/exception | `ops.blood:728-738,837-844,1138-1160` |
| `math.expm` spurious attribute | `hasattr(math,'expm')` True | `modules.blood:71-72` |
| `range`/indexing reject `__index__` and big ints | TypeError | `builtins.blood:188-199`; `attr.blood:725` |
| `%` formatting mapping/dict/extra args/%d-float/%c-range; format `F`/`#g`/unknown-code message | wrong output/errors | `format.blood:511,590,894,892-1013` |
| f-string nested format specs unsupported; error line relative | SyntaxError/line 1 | `parser.blood:1412+` |
| Embedding: no runtime line/file, `<string>` hardcode, `sys.exit` stderr, globals leak/drop, no limits | host probe output | `interpreter.blood:66-82,105-138`; `vm.blood:806` |
| `package.blood` entry wrong; AGENTS build broken; dependency example needs workspace | build errors | `package.blood:3`; `AGENTS.md:9`; `docs/EMBEDDING.md:75+` |
| Docs drift: lint count, Reporter/REPL, README "full set of str methods", stale PROOFS anchors | text vs code | `CONFORMANCE.md:12`; `ARCHITECTURE.md:8,13`; `README.md:30` |

---

## 10. Prioritized action list

**P0 — required before claiming safe embedding / release**
1. Close all remaining crash traps (C1): checked/saturating arithmetic in `slice_bounds` (step/`-step`/span), range iterator `cur+step`, range slicing multiplications, format precision + `%` width/precision parsing, `mod_pow`/`mod_inverse` with `i64::MIN`, `math_lcm/gcd/comb/perm`; add a boundary test table (`±2**63`, `2**62` steps, huge format specs) to `blood test` and the oracle.
2. Eliminate native stack overflows (C2): parser depth guard; evaluator/repr/eq/descriptor recursion guards; cyclic-container handling (`[...]`/`{...}`, `RecursionError` for equality); fuzz nested/cyclic source.
3. Fix Python data-model invariants (H1/H2): identity fast path for NaN/containers in eq/lookup; consistent int/float/BigInt hash; property tests for `== ⇒ hash==` and identity membership.
4. Fix embedding contract (H3): `PyErr.line` everywhere + real filename in tracebacks; `sys.exit` handling (no stderr for int, message for str, big-int exit code); CLI stderr verbatim; filter/document globals bridge; update EMBEDDING.md claims.
5. Fix packaging (H4): `package.blood` entry, AGENTS.md, workspace requirement docs; add a CI test that builds an external host.

**P1 — correctness and runtime safety for untrusted code**
6. Add embedding limits: `max_steps`, `max_depth`, `max_output_bytes`, format/allocation caps, mutation-during-iteration `RuntimeError`; expose via `run_*` config (H5).
7. Fix evaluator semantics (M1): single-evaluation augmented assignment (evaluate target object/index once into an lvalue), compile-time rejection of module-level `return`/`break`/`continue`, walrus locals + nested comp scope, positional-only enforcement, duplicate `**` kwargs, class-body flow error message.
8. Fix builtins/numeric/format gaps (M2/M3): `len(range)` overflow/BigInt, `round` Big/negative nd, 3-arg `pow` big/negative modulus, `math.lcm` Big, `list/str * Big` OverflowError, `0.0 ** -1`, `range`/`__index__`, bytes membership ValueError, `math.expm` removal, `sum`/`enumerate` kwargs, `print(file=)` reject-or-support, `%` mapping/dict/extra args/%d/%c, `format` `F`/`#g`/error messages/`format_int` precision, f-string nested specs + line offsets.
9. Expand tests (M6): unit tests per domain module for every fixed bug; oracle edge corpus (`t2_edges`, `t3_hostile`); parser/eval fuzz seeds; embedding contract tests; benchmark coverage for sets/string indexing/bigint.

**P2 — architecture and maintainability**
10. Refactor: split `builtins`/`format`/`attr`/`methods_coll` by responsibility; single table for builtin class ids/names (remove `CLS_*` ordering coupling); dedupe C3 MRO/`fnv1a`/string-slice/format helpers; delete dead code and no-op catches; fix the 17 lint advice items (group bool flags into option structs, `reserve` in `big_set_bit`, remove unused fails/`@overflow(wrap)`).
11. Define a narrow embedding facade in `application/` (or a new `pythonplon.api` module) exposing `Session`/`Limit`/`Binding` and keep `Vm` internals private; move port default-adapter binding out of `ports/` into the composition root; consider removing/implementing `Reporter` in the architecture diagram; extend hooks for host builtins/import/print later.
12. Performance: hash-index sets (reuse dict-style `Map`/chains), add borrow-based string accessors for iteration/indexing/hot lookups, reduce per-call param/env clones, reserve in bigint hot loops; extend `bench/` with set, string-index, bigint and exception kernels.
13. Documentation hygiene: update lint count (17), README wording ("implemented methods" not "full set"), ARCHITECTURE diagram (no REPL/Reporter unless implemented), EMBEDDING limitations (traps fixed → then state guarantees precisely; dependency workspace; globals semantics; demo stderr), PROOFS line anchors + resolution table for §3.10 items + link invariant I10–I12 for safety (no traps, depth bounds, data-model invariants).


---

## Addendum: status after remediation and generator/contextlib work

This audit reflects the tree at commit `932a5f4` plus the concurrent review fixes. Since then:

- The audit-driven fixes from both remediation rounds were applied (`f837498` and follow-ups):
  generator/contextlib support, resource-safety guards (range/slice/format/pow/parser/eval-depth/
  cyclic repr/iteration mutation), NaN identity and numeric hash consistency, embedding contract
  corrections (entry point, error lines/filename, SystemExit stderr, newline trimming, bindings),
  module-level control-flow rejection, `sum`/`enumerate` keywords, and `math.expm` alias removal.
- Generators (`yield`, `send`, `throw`, `close`, `yield from`, lazy generator expressions) are now
  implemented via a stack-machine bytecode compiler and resumable executor in
  `src/domain/generators.blood`, and `contextlib` (`contextmanager`, `suppress`) in
  `src/domain/contextlib.blood`.
- Current gates: `blood test` 43/43, `blood check` ok, `blood lint` 0 errors / 0 warnings,
  differential oracle **35/35 files pass (~2282 checks)**, benchmark outputs match CPython.

Remaining open items from the findings above (not blocking the 35/35 conformance gate): complex
numbers (no complex type), `async`/`await`, `exec`/`eval`, file I/O builtins and the wider stdlib,
garbage collection, sets still use linear storage (dicts are hash-indexed), augmented-assignment
target re-evaluation for subscript/attribute targets, positional-only `/` parameters not enforced,
`round` on BigInt ignores `ndigits`, f-string sub-expression syntax errors report relative line
numbers, and there is still no true host-isolation sandbox (arbitrary Python code runs with the
process's resources; embedding limits are advisory rather than a capability sandbox).
