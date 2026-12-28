# Differential conformance corpus

This directory is the CPython conformance corpus for pythonplon. Each
`*.py` file is a self-contained, deterministic Python 3.9 program that prints
a transcript of checks. The oracle is CPython 3.9 (`python3`); the committed
transcripts in `expected/` are the gold outputs that pythonplon must match
byte-for-byte (after line-ending normalization).

## Layout

```
tests/conformance/
  README.md
  t1_*.py                 tier 1: core language subset
  t2_*.py                 tier 2: broader language/library coverage
  t3_*.py                 tier 3: advanced / stretch semantics
  expected/
    <name>.out            expected stdout for <name>.py
    <name>.status         only present when expected exit code != 0
tests/tools/oracle.py     oracle runner (regenerate, compare, diff, json)
```

Every corpus file follows the same pattern:

- A small `check(label, got, want)` helper prints `PASS label repr(got)` or
  `FAIL label repr(got) != repr(want)`.
- Files end with `SUMMARY passed=N failed=M`.
- Files must be deterministic: no printing of set/dict hash order, `id()`,
  addresses, time, randomness, or filesystem-dependent values. Prefer
  `sorted(...)` when printing sets.
- Error tests catch exceptions and print `type(exc).__name__` / `err.args`
  rather than letting a traceback escape.

## Tiers

- **t1** — core language subset: integer/float/bool literals and arithmetic
  (including big ints), strings and common methods, control flow, functions,
  default/keyword/`*args`/`**kwargs`, recursion, closures, lists/tuples/dicts/
  sets basics, slicing, core builtins, exceptions, classes and inheritance,
  comprehensions, lambda, unpacking, `global`/`nonlocal`. 15 files, 30+
  checks each.
- **t2** — broader coverage: string formatting (`%`, `.format`, f-strings),
  string methods, operator nuances (floor division/modulo signs, precedence,
  short-circuit, identity), float repr rules, late binding and scoping,
  dunder methods, cooperative `super()`/MRO, sorting, iteration protocol,
  slicing edge cases, exception chaining/`assert`, advanced unpacking and
  walrus. 12 files.
- **t3** — advanced/stretch semantics: generators (`yield`, `send`, `throw`,
  `close`, `yield from`, generator expressions), decorators, properties and
  descriptors, context managers and `contextlib`, metaclasses, extended
  set/frozenset semantics, bytes/bytearray, and the `math` module. 8 files.

## Adding a test

1. Create `tests/conformance/tN_<topic>.py` using the `check(...)` pattern,
   keeping output deterministic and runtime well under 0.2s.
2. Verify it runs cleanly under CPython:
   `python3 tests/conformance/tN_<topic>.py`
3. Regenerate expected transcripts:
   `python3 tests/tools/oracle.py --write-expected`
   (or add `--filter <topic>` to regenerate only matching files).
4. Re-run the baseline check:
   `python3 tests/tools/oracle.py`
5. Commit both the `.py` file and `expected/<name>.out` (plus `<name>.status`
   only if the expected exit code is nonzero).

## Running the oracle tool

```sh
# Validate that current CPython output still matches committed expected/ files
python3 tests/tools/oracle.py

# Regenerate expected/ from CPython
python3 tests/tools/oracle.py --write-expected

# Compare a pythonplon binary against expected/
python3 tests/tools/oracle.py --bin ./pythonplon

# Filter subset
python3 tests/tools/oracle.py --bin ./pythonplon --tier t1 --filter strings

# Machine-readable results
python3 tests/tools/oracle.py --bin ./pythonplon --json

# Per-file timeout (seconds)
python3 tests/tools/oracle.py --bin ./pythonplon --timeout 5
```

`--bin` defaults to `$PYTHONPLON_BIN`, then `./pythonplon` if it exists and is
executable. The default invocation is `BIN <file>`; `--args-mode` accepts
presets `file` (default), `flag` (`BIN --file <file>`), `run`
(`BIN run <file>`), or a template such as `--args-mode "{bin} exec {file}"`.
The runner exits nonzero when any file fails, prints a unified diff (first
~40 lines) for failures, and reports pass/fail counts plus an approximate
check count parsed from each transcript's `SUMMARY` line.
