# pythonplon

A Python 3 interpreter written in [Blood](https://github.com/anomalyco/blood), designed to be
**embeddable** in other Blood applications. It is a pure, host-free core: lexer, parser, tree-walking
evaluator, object model, arbitrary-precision integers, builtins and methods for the core language.
The outside world (files, stdio, argv) is reached only through narrow adapters.

```
$ blood build pythonplon.cli.main -o ./pythonplon
$ ./pythonplon -c "print(sum(i * i for i in range(10)))"
285
$ ./pythonplon script.py arg1 arg2
```

## Features

- **Python 3.9 core language**: indentation-based blocks, all numeric/string/container literals
  (triple-quoted, raw, bytes, f-strings including `!r`/`:spec`/`=` debug syntax), operators with
  Python precedence and semantics, functions, closures, lambdas, default/keyword/`*args`/`**kwargs`,
  classes, inheritance with **C3 MRO**, `super()`, `@property`/`@classmethod`/`@staticmethod`,
  descriptors with `__get__`/`__set__`/`__delete__`/`__set_name__`, `__init_subclass__`,
  metaclasses (including `__new__`, `__call__`, `__prepare__`-free), dunder operators, comparisons,
  comprehensions, generator expressions (lazy), `try/except/else/finally`, `raise ... from`,
  `with` protocol, `global`/`nonlocal`, unpacking, slicing, walrus `:=`, `del`, `assert`.
- **Object model**: `bool`/`int` (arbitrary precision via exact BigInt)/`float`/`str`/`bytes`/
  `bytearray`/`list`/`tuple`/`dict` (insertion ordered, hash-indexed)/`set`/`frozenset`/`range`/
  `slice`/iterators/classes/instances/functions/bound methods/modules.
- **Generators and context managers**: true resumable generators compiled to an internal stack-machine
  (`yield` as expression, `send`, `throw`, `close`, `return` value in `StopIteration`, `yield from`
  delegation, `try/except/finally` across suspension points, lazy generator expressions);
  `with` protocol; built-in `contextlib` module with `contextmanager` and `suppress`.
- **Builtins and methods**: `print`, `len`, `range`, `int`, `float`, `str`, `bool`, `list`, `tuple`,
  `dict`, `set`, `frozenset`, `bytes`, `bytearray`, `abs`, `min`, `max`, `sum`, `sorted`, `reversed`,
  `enumerate`, `zip`, `map`, `filter`, `any`, `all`, `isinstance`, `issubclass`, `type`, `repr`,
  `ord`, `chr`, `id`, `hash`, `round`, `divmod`, `pow` (including 3-argument modular pow), `callable`,
  `iter`, `next`, `getattr`/`setattr`/`hasattr`/`delattr`, `format`, `hex`/`oct`/`bin`, `ascii`,
  `super`, `dir`, `vars`, `object`; the full set of `str` methods (including `format`, `format_map`,
  `expandtabs`, `isascii`, `isprintable`), `bytes`/`bytearray` methods, `list`/`tuple`/`dict`/`set`
  methods, numeric methods (`bit_length`, `bit_count`, `is_integer`, `hex`, `as_integer_ratio`).
- **Modules**: `math` (60+ functions including `isqrt`, `lcm`, `gcd`, `comb`, `perm`, `dist`,
  `fsum` with Shewchuk exact partials, `modf`, `remainder`, `ldexp`, `isclose`), `sys` (`argv`,
  `version`, `version_info`, `maxsize`, `exit`), `contextlib` (`contextmanager`, `suppress`).
- **Embedding API**: `pythonplon.app.run_source`, `run_string`, `run_embedded`,
  `run_with_bindings` — pure functions with no host services, returning captured stdout/stderr and
  exit code. See [docs/EMBEDDING.md](docs/EMBEDDING.md).

## Project layout

```
package.blood                 Blood package manifest (entry: pythonplon.cli.main)
src/
  domain/                     Pure language core (no I/O, no host services)
    value.blood               Value (Copy tagged union) + BuiltinId
    token.blood lexer.blood   Tokenizer (indentation, literals, operators)
    ast.blood parser.blood    Arena AST + recursive-descent/Pratt parser
    vm.blood                  Heap arenas, environments, builtin registration
    error.blood               PyErr + built-in exception class ids
    ops.blood                 Python operators, truthiness, comparisons, hashing
    bigint.blood              Arbitrary-precision integer arithmetic
    attr.blood                Attribute/descriptor/subscript protocol, dict/set storage
    iter.blood                Iterator protocol and iterator kinds
    format.blood              repr/str, float shortest round-trip, format spec, str.format, %
    eval.blood call.blood     Evaluator (Flow), calling, classes, closures, exceptions
    builtins.blood            Builtin functions, class constructors, math builtins
    methods*.blood            Builtin methods for str, list/tuple/dict/set/int/float, bytes
    generators.blood          Generator bytecode compiler + resumable execution (yield/send/throw/close/yield from)
    contextlib.blood          Built-in contextlib support (contextmanager, suppress)
    modules.blood             Built-in `math`, `sys` and `contextlib` modules
  application/
    interpreter.blood         Use cases: run_source / run_string / run_embedded / run_with_bindings
    interpreter_tests.blood   Embedding tests
  ports/
    source_loader.blood       Port: SourceLoader service (load(path) -> str)
  adapters/
    cli.blood                 CLI adapter (argv, stdin? no, files, stdio, -c)
    loaders.blood             Live SourceLoader adapter using std.sys.Fs
examples/
  embed_demo.blood            Example host application embedding pythonplon
tests/
  tools/oracle.py             Differential conformance runner (CPython vs pythonplon)
  conformance/                35-file corpus (~2282 checks) with expected transcripts
bench/
  benchmarks.py               Pure-Python benchmark kernels
  run_bench.py                Timing harness comparing against CPython
docs/
  EMBEDDING.md                How to embed pythonplon in Blood apps
  CONFORMANCE.md              Evidence log: conformance results, benchmarks, optimization rounds
  formal/PROOFS.md            Formal specification, invariants and proofs
  adr/                        Architecture decision records
```

See [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/adr](docs/adr) for the hexagonal design, dependency
rules and key decisions.

## Development

Requires Blood 0.0.25 (or compatible) and Clang 16+.

```sh
blood test                      # Blood unit tests (43 tests across lexer/parser/embedding/demo)
blood check                     # type/ownership/failure checking
blood lint                      # 0 errors, 0 warnings
blood build pythonplon.cli.main -o ./pythonplon
python3 tests/tools/oracle.py --bin ./pythonplon      # differential conformance vs CPython 3.9
python3 tests/tools/oracle.py --write-expected        # regenerate expected transcripts (oracle)
python3 bench/run_bench.py --runs 5                   # performance comparison vs CPython
blood run pythonplon.examples.embed_demo.main         # embedding demo
```

## Status and known limitations

- Differential conformance: **35 / 35** corpus files pass (~2282 individual checks): all tier-1
  (15/15), tier-2 (12/12) and tier-3 (8/8) files, including generators (`yield`, `send`, `throw`,
  `close`, `yield from`, lazy generator expressions) and `contextlib` (`contextmanager`, `suppress`).
- Not implemented: complex numbers (`(-1.0) ** 0.5` evaluates to NaN instead of a complex value),
  `async`/`await`, `exec`/`eval`, file I/O builtins (`open`), stdlib modules beyond `math`, `sys`
  and `contextlib`, garbage collection (execution is bounded by process lifetime; arenas are
  append-only), full Unicode case-fold/category tables (ASCII + common ranges implemented),
  recursion limit around ~900 Python frames, and a handful of minor edge semantics listed at the
  end of `docs/CONFORMANCE.md` (augmented-assignment target re-evaluation, positional-only `/`
  parameters, `round` on BigInt with `ndigits`, f-string sub-expression error line offsets).
- See `docs/CONFORMANCE.md` for exact numbers and `docs/formal/PROOFS.md` for formally stated
  invariants and proof sketches.

## License

See the repository root for project licensing details.
