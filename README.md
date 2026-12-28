# pythonplon

A Python 3 interpreter written in [Blood](https://github.com/anomalyco/blood), designed to be
**embeddable** in other Blood applications. Lexer, parser, compiler/interpreter VM, object model,
arbitrary-precision integers, builtins and methods form the language core. Runtime file access
(`open`, `os`, `io`) is explicit through the Blood `std.sys.Fs` capability (the `main` entry point
auto-wires `std.sys.SystemFs`); stdio and process arguments are reached through adapters.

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
  `run_with_bindings` — execution functions declare `needs { std.sys.Fs }` (auto-wired in a `main`
  entry point), returning captured stdout/stderr and exit code. Parsing/VM construction stay
  service-free. See [docs/EMBEDDING.md](docs/EMBEDDING.md).

## Project layout

```
package.blood                 Blood package manifest (entry: pythonplon.cli.main)
src/
  domain/                     Language core (lexer/parser/VM; runtime FS via std.sys.Fs)
    value.blood               Value (Copy tagged union) + BuiltinId
    token.blood lexer.blood   Tokenizer (indentation, literals, operators)
    ast.blood parser.blood    Arena AST + recursive-descent/Pratt parser
    vm.blood                  Heap arenas, environments, builtin registration
    error.blood               PyErr + built-in exception class ids
    ops.blood                 Python operators, truthiness, comparisons, hashing
    bigint.blood              Arbitrary-precision integer arithmetic
    complex.blood             Complex numbers (arena objects, arithmetic, parsing, repr)
    attr.blood                Attribute/descriptor/subscript protocol, dict/set storage
    iter.blood                Iterator protocol and iterator kinds
    format.blood              repr/str, float shortest round-trip, format spec, str.format, %
    eval.blood call.blood     Evaluator (Flow), calling, classes, closures, exceptions
    builtins.blood            Builtin functions, class constructors, math builtins
    methods*.blood            Builtin methods for str, list/tuple/dict/set/int/float, bytes
    generators.blood          Generator bytecode compiler + resumable execution (yield/send/throw/close/yield from/await/async for/async with)
    async_runtime.blood       Coroutine driving, awaitables, async generators, async iteration helpers
    contextlib.blood          Built-in contextlib support (contextmanager, suppress)
    modules.blood             Native `math`, `sys`, `time`, `builtins`, module importer and `sys.modules`
    imports.blood             Pure AST import collector + shim-module registry
    runtime_eval.blood        Dynamic `eval`/`exec` over cloned/merged program arenas
    host_fs.blood             Host filesystem builtins backing os/io (std.sys.Fs)
    shims.blood               Embedded Python shims (`itertools`, `re`, `io`, `os`/`posixpath`, `asyncio`, `unittest`, ...)
  application/
    interpreter.blood         Use cases: run_source / run_string / run_embedded / run_with_bindings
    interpreter_tests.blood   Embedding tests
  ports/
    source_loader.blood       Port: SourceLoader service (load(path) -> str)
  adapters/
    cli.blood                 CLI adapter (argv, files, stdio, -c, stdlib path discovery)
    loaders.blood             Live SourceLoader adapter using std.sys.Fs
    stdlib_loader.blood       Recursive .py loader parsing stdlib modules into Program
examples/
  embed_demo.blood            Example host application embedding pythonplon
tests/
  tools/oracle.py             Differential conformance runner (CPython vs pythonplon)
  tools/cpython_tests.py      Runs the vendored CPython v3.9.6 test subset
  conformance/                35-file corpus (~2282 checks) with expected transcripts
  cpython/                    15 CPython v3.9.6 unittest files (88 tests)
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
blood test                      # Blood unit tests (53 tests across lexer/parser/embedding/demo)
blood check                     # type/ownership/failure checking
blood lint                      # 0 errors
blood build pythonplon.cli.main -o ./pythonplon
python3 tests/tools/oracle.py --bin ./pythonplon      # differential conformance vs CPython 3.9
python3 tests/tools/cpython_tests.py --bin ./pythonplon # CPython v3.9.6 test subset
python3 tests/tools/oracle.py --write-expected        # regenerate expected transcripts (oracle)
python3 bench/run_bench.py --runs 5                   # performance comparison vs CPython
blood run pythonplon.examples.embed_demo.main         # embedding demo
```

## Status and known limitations

- Differential conformance: **38 / 38** corpus files pass (~2469 individual checks): all tier-1
  (15/15), tier-2 (12/12) and tier-3 (10/10) files, including generators (`yield`, `send`, `throw`,
  `close`, `yield from`, lazy generator expressions), `contextlib` (`contextmanager`, `suppress`),
  complex numbers (`1j` literals, arithmetic, constructor/string parsing, repr/format, `cmath`) and
  async/await (coroutines, awaitables, async generators `asend`/`athrow`/`aclose`, `async for`,
  `async with`, async comprehensions/generator expressions and a concurrent cooperative
  `asyncio` event loop).
- Standard library: the CLI discovers the host Python 3.9 `Lib/` tree (or `PYTHONPLON_PATH` /
  `PYTHONPLON_STDLIB`), recursively parses imported `.py` files into the shared arena, and runs
  real stdlib modules such as `functools`, `copy`, `types`, `abc`, `weakref`, `reprlib`, `heapq`,
  `bisect`, `operator`, `keyword`, `__future__`, `collections` internals and `contextlib`. Missing
  C-backed or platform modules are replaced by embedded Python shims (`itertools`, `_thread`,
  `_weakref`, `_abc`, `_collections`, `collections.namedtuple`, `gc`, a `unittest` test harness,
  a small `test.support`, `re`, `io`, `os`/`posixpath` over the host filesystem, `codecs`, `cmath`,
  `asyncio` and `inspect`). `eval`/`exec`/`compile`, relative/package imports, `sys.path`,
  `sys.modules`, `__import__`, star imports and `__main__` module registration are implemented.
  With these modules, real stdlib `json`, `textwrap`, `dataclasses`/`fnmatch` dependencies and
  more now import and run.
- CPython tests: **15 / 15** vendored CPython v3.9.6 test files pass (88 test methods).
- Complex numbers are IEEE-double based (`complex.blood`) with CPython-compatible literals,
  arithmetic, `complex()`/string conversion, repr/format, hashing, `abs`/`conjugate` and a `cmath`
  shim; no exact arbitrary-precision complex arithmetic.
- Async/await is implemented on the generator VM with real suspension: `async def` returns real
  coroutine objects, `AwaitOp` delegates to coroutines/`__await__` generators so awaiting a pending
  `Future`/timer yields control to the caller, `async for` and async comprehensions/generator
  expressions compile to resumable bytecode, `with`/`async with` compile to suspendible
  try/finally bytecode, and async generators expose `asend`/`athrow`/`aclose`. The `asyncio`
  shim is a cooperative event loop (`Future`, `Task`, `create_task`, `ensure_future`,
  `run`, `run_until_complete`, `sleep`, `gather`, `as_completed`, `wait`, `wait_for`, `shield`,
  `Event`, `Lock`, `Semaphore`, `Queue`, `LifoQueue`, `PriorityQueue`, `Condition`,
  cancellation and `iscoroutine*`). `inspect` and `cmath` shims are included as well.
  The loop uses a real monotonic clock (`std.perf.now_ns` through the native `time` module):
  `loop.time()` advances with real elapsed time, `asyncio.sleep(delay)` and `time.sleep(delay)`
  really wait for that duration (in-process busy-wait), and timers fire in real deadline order
  while other tasks continue to be scheduled cooperatively.
- The native `time` module provides real monotonic/perf-counter clocks (`std.perf.now_ns`),
  real sleeping (`time.sleep`), and real UTC wall-clock `time.time()`/`time.time_ns()`: the CLI
  captures `std.time.wall_ns()` once at startup and feeds it into the VM wall-clock base (the
  monotonic intrinsic advances it in real time thereafter). Embedded hosts can pass a real wall
  clock with `pythonplon.app.run_source_with_wall_clock` / `run_string_with_wall_clock` using
  `std.time.wall_ns()`; plain `run_string` without a supplied wall clock keeps the epoch-offset
  monotonic fallback.
- `re` is a pure-Python backtracking engine shim (literals, classes, quantifiers, groups,
  backreferences, anchors, lookaround, inline/scoped flags, bytes patterns, `sub`/`split`/
  `findall`/`finditer`/`scanner`, cache); it does not implement locale-specific regex behavior.
- `io` (StringIO, BytesIO, FileIO, Buffered*/TextIOWrapper, `open`, `io.open`) and `os`/`os.path`
  use a real host filesystem backend (`domain/host_fs.blood` + `std.sys.Fs`): `open` reads/writes
  actual files, and `os.listdir/mkdir/makedirs/remove/rmdir/rename/stat/resolve/readlink/walk`,
  `os.getcwd/chdir`, and `os.path` operations reflect host directories. `os.chdir` tracks a
  per-interpreter cwd while all native paths are resolved absolute; `os.environ` starts with
  deterministic POSIX defaults (not the host environment), and `os.urandom` is deterministic.
  Sockets, subprocesses, real `os.open`/file-descriptor semantics, and `os.environ` host sync are
  not implemented. `io`/`os` errors map `std.sys.IoError` kinds to FileNotFoundError/
  FileExistsError/IsADirectoryError/NotADirectoryError/PermissionError/OSError.
- Executing Python code now requires the `std.sys.Fs` capability because any call can reach
  `open`/`os`; `main` auto-wires `std.sys.SystemFs`, while tests/embedded hosts declare
  `needs { std.sys.Fs }` / `provide { std.sys.SystemFs }`.
- Not implemented: C extensions and modules needing them (`_io`, `_sre`/`re` C engine,
  `_struct`/`struct`, `array`, `zlib`, ...), host `os.environ` access, garbage collection (arenas
  are append-only), full Unicode case-fold/category tables (ASCII + common ranges implemented),
  recursion limit around ~900 Python frames, and a handful of minor edge semantics listed at the
  end of `docs/CONFORMANCE.md`.
- See `docs/CONFORMANCE.md` for exact numbers and `docs/formal/PROOFS.md` for formally stated
  invariants and proof sketches.

## License

See the repository root for project licensing details.
