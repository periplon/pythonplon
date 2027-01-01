# pythonplon

A Python 3 interpreter written in [Blood](https://github.com/anomalyco/blood), designed to be
**embeddable** in other Blood applications. Lexer, parser, compiler/interpreter VM, object model,
arbitrary-precision integers, builtins and methods form the language core. Runtime host access (`open`, `os`, `io`, sockets, subprocess, environment, randomness, OS
threads) is explicit through the Blood capabilities `std.sys.{Fs,Process,Env,Net,Random,Threads}`
(the CLI `main` auto-wires the default layers; the interpreter embedding API needs
`Fs,Process,Net,Random,Threads`, while `Env` is used by the CLI adapter to snapshot the host
environment); stdio and process arguments are reached through adapters.

```
$ blood build pythonplon.cli.main -o ./pythonplon
$ ./pythonplon -c "print(sum(i * i for i in range(10)))"
285
$ ./pythonplon script.py arg1 arg2
$ ./pythonplon
Python 3.9.6 (pythonplon)
Type "help", "copyright", "credits" or "license" for more information.
>>> x = 10
>>> def square(n):
...     return n * n
...
>>> x
10
>>> square(x) + _
110
```

## Features

- **Python 3.9 core language**: indentation-based blocks, all numeric/string/container literals
  (triple-quoted, raw, bytes, f-strings including `!r`/`:spec`/`=` debug syntax), operators with
  Python precedence and semantics, functions, closures, lambdas, default/keyword/`*args`/`**kwargs`,
  classes, inheritance with **C3 MRO**, `super()`, `@property`/`@classmethod`/`@staticmethod`,
  descriptors with `__get__`/`__set__`/`__delete__`/`__set_name__`, `__init_subclass__`,
  metaclasses (`__new__`, `__call__`, `__prepare__` namespaces), `__mro_entries__`/`__orig_bases__`
  generic bases, class/module `__annotations__`, dunder operators, comparisons, comprehensions,
  generator expressions (lazy), `try/except/else/finally`, `raise ... from`, `with` protocol,
  `global`/`nonlocal`, unpacking, slicing, walrus `:=`, `del`, `assert`, augmented-assignment
  single-evaluation targets, nested f-string format specs.
- **Object model**: `bool`/`int` (arbitrary precision via exact BigInt)/`float`/`str`/`bytes`/
  `bytearray`/`list`/`tuple`/`dict` (insertion ordered, hash-indexed)/`set`/`frozenset`/`range`/
  `slice`/iterators/classes/instances/functions/bound methods/modules.
- **Interactive REPL**: `./pythonplon` starts a Python 3.9.6-style persistent REPL when stdin is a
  TTY (`-i` forces it, including after a script or `-c`, preserving its globals; piped stdin without
  `-i` runs as a `<stdin>` script, matching `python3`). Prompts (`>>> ` / `... `, customizable via
  `sys.ps1`/`sys.ps2`) and the banner go to stderr; expression statements display `repr` (including
  `1; 2` and top-level expressions inside `if`/`for`) and update `_`; multiline compound blocks wait
  for a blank line, brackets/triple strings/backslashes continue, errors recover without losing
  state, and imports/modules persist across entries. On a real TTY the prompt provides raw-mode
  history/cursor/grapheme editing, tab completion, bracketed multi-line paste and Ctrl-C prompt
  cancel (rendering through `/dev/tty` or stdout TTY when stderr is redirected); a scoped I/O pump streams
  output live and backs `input()`/`sys.stdin.read*` in the REPL, `-i` initial block, script/batch
  modes, and embedded capture hosts (ambient `Stdio` or `run_*_with_input`); SIGINT in
  interactive, script/batch and embedded runs at VM checkpoints and in sliced long
  builtins (`time.sleep`, iteration/sort, file/FIFO/network I/O, blocked stdin reads) raises
  catchable `KeyboardInterrupt`; tracebacks carry the full call stack with
  file/line frames; syntax errors show source carets; `sys.displayhook` overrides, non-str
  prompts, `sys.path[0] == ''`, fuller `help()` and full `credits`/`license` texts work;
  `exit()`/`quit()`/`sys.exit` status handling, `-q` quiet banner, per-entry
  `--max-steps`/`--timeout-ms`, and embedded `run_*_with_input` stdin bridges are supported. See
  [docs/REPL.md](docs/REPL.md).
- **Generators and context managers**: true resumable generators compiled to an internal stack-machine
  (`yield` as expression, `send`, `throw`, `close`, `return` value in `StopIteration`, `yield from`
  delegation, `try/except/finally` across suspension points, lazy generator expressions);
  `with` protocol; built-in `contextlib` module with `contextmanager` and `suppress`.
- **Builtins and methods**: `print`, `len`, `range`, `int`, `float`, `str`, `bool`, `list`, `tuple`,
  `dict`, `set`, `frozenset`, `bytes`, `bytearray`, `abs`, `min`, `max`, `sum`, `sorted`, `reversed`,
  `enumerate`, `zip`, `map`, `filter`, `any`, `all`, `isinstance`, `issubclass`, `type`, `repr`,
  `ord`, `chr`, `id`, `hash`, `round`, `divmod`, `pow` (including 3-argument modular pow), `callable`,
  `iter`, `next`, `getattr`/`setattr`/`hasattr`/`delattr`, `format`, `hex`/`oct`/`bin`, `ascii`,
  `super`, `dir`, `vars`, `object`, `input`, `breakpoint`, `open`, `compile`/`eval`/`exec`;
  `str` methods (`format`, `format_map`, `expandtabs`, `isascii`, `isprintable`, `translate`, ...),
  `bytes`/`bytearray` methods (including `%` formatting, `translate`, `maketrans`, `expandtabs`),
  `list`/`tuple`/`dict`/`set` methods, numeric methods (`to_bytes`, `from_bytes`, `bit_length`,
  `bit_count`, `is_integer`, `hex`, `as_integer_ratio`, `__index__`), `memoryview` basics, user
  iterator `__next__`, builtin container subclassing, and `print(file=...)`.
- **Modules**: `math` (70+ functions including `isqrt`, `lcm`, `gcd`, `comb`, `perm`, `dist`,
  `fsum` with Shewchuk exact partials, `modf`, `remainder`, `ldexp`, `isclose`, hyperbolic,
  `frexp`, `ulp`, `erf`/`erfc`), `sys` (`argv`, `version`, `version_info`, `maxsize`, `exit`,
  `path`, `modules`, stdio streams, `_getframe` basic frame, `hash_info`/`float_info`/`int_info`,
  stubs), `time` (monotonic/perf/wall clocks, sleep, `gmtime`/`strftime`/`strptime`/`mktime`/
  `asctime`/`struct_time`/`clock_gettime`/`get_clock_info`), `contextlib`, `socket` (real TCP via
  `std.sys.Net`), `subprocess` (real process execution via `std.sys.Process`), `sqlite3` (via host
  sqlite3 CLI), plus embedded shims for `re`, `io`, `os`/`posixpath`, `hashlib`, `base64`,
  `struct`, `array`, `zlib`, `csv`, `json`, `collections`, `itertools`, `codecs`, `cmath`,
  `asyncio`, `threading` (real OS threads), `logging`, `unittest`, `inspect`, `dataclasses`,
  `typing`, `enum`, `pathlib`, `shutil`, `tempfile`, `decimal`, `fractions`, `statistics`, `random`,
  `errno`, `atexit`, `contextvars`.
- **Performance**: benchmark kernels (`python3 bench/run_bench.py --runs 5`) run at **0.5x–0.8x**
  of CPython 3.9 wall time (including process startup), and realistic example workloads
  (`python3 bench/run_workloads.py --runs 5`: ML, CSV/data analysis, ray tracing, Mandelbrot and
  regex log parsing) run at **0.86x–1.59x** of CPython 3.9 with byte-identical outputs. Fast paths
  include frame reuse and allocation-free call plans (including default arguments), direct
  local/attribute/loop fast paths, inline instance attributes, int-key dict/list/sort fast paths,
  string metadata/character interning, native fast paths for regex matching/groups and CSV
  parse/write, token-aware lazy shim loading, and a fast no-import CLI startup path (~0.1 ms
  internal work, a few ms per process including native exec overhead vs ~20 ms for CPython 3.9).
  Peak RSS is also below CPython on the measured kernels (3–29 MB; class instantiations are
  13.4 MB vs CPython's 9.3 MB because arena objects are not garbage-collected; an empty script
  starts at ~2.2 MB peak RSS). Outputs are checked byte-for-byte against CPython.
- **Embedding API**: `pythonplon.app.run_source`, `run_string`, `run_embedded`,
  `run_with_bindings` — execution functions declare `needs { std.sys.Fs, std.sys.Process,
  std.sys.Net, std.sys.Random, std.sys.Threads }` (auto-wired in a `main` entry point),
  returning captured stdout/stderr and exit code. `run_string_with_limits` /
  `run_source_with_limits` / `run_program_with_limits` add a step budget and wall-clock timeout;
  the CLI exposes `--max-steps N` and `--timeout-ms N`. Parsing/VM construction stay
  service-free. See [docs/EMBEDDING.md](docs/EMBEDDING.md).

## Project layout

```
package.blood                 Blood package manifest (entry: pythonplon.cli.main)
src/
  domain/                     Language core (lexer/parser/VM; host capabilities Fs/Process/Env/Net)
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
    repl_input.blood          Pure REPL input-completeness/compound-statement policy
    runtime_eval.blood        Dynamic `eval`/`exec` over aligned program arenas
    host_fs.blood             Host filesystem builtins backing os/io (std.sys.Fs)
    host_proc.blood           Process execution builtins backing subprocess (std.sys.Process)
    host_env.blood            Program env snapshot consumed by os.environ (host Env snapshot taken by CLI)
    host_net.blood            Socket builtins backing socket (std.sys.Net)
    host_random.blood         Cryptographic randomness backing os.urandom (std.sys.Random)
    host_thread.blood         Real OS-thread execution for threading/_thread (std.sys.Threads)
    shims.blood               Embedded Python shims (`itertools`, `re`, `io`, `os`/`posixpath`, `asyncio`, `unittest`, ...)
  application/
    interpreter.blood         Use cases: run_source / run_string / run_embedded / run_with_bindings
    repl.blood                Persistent REPL session (Program + VM, parse/execute, errors, SystemExit)
    interpreter_tests.blood   Embedding tests
    repl_tests.blood          REPL session and display regression tests
  ports/
    source_loader.blood       Port: SourceLoader service (load(path) -> str)
  adapters/
    cli.blood                 CLI adapter (argv, files, stdio, -c, -i/-q, stdlib path discovery)
    repl.blood                Interactive line reader/prompt loop and entry dispatch
    cli_tests.blood           CLI/REPL integration tests via Stdio.Capture and Env.Test
    loaders.blood             Live SourceLoader adapter using std.sys.Fs
    stdlib_loader.blood       Recursive .py loader parsing stdlib modules into Program
examples/
  embed_demo.blood            Example host application embedding pythonplon
tests/
  tools/oracle.py             Differential conformance runner (CPython vs pythonplon)
  tools/cpython_tests.py      Runs the vendored CPython v3.9.6 test subset
  tools/repl_conformance.py   Differential pipe/script REPL scenarios (48 scenarios)
  tools/repl_pty.py           Real PTY REPL harness and visual transcript capture
  conformance/                39-file corpus (~2575 checks) with expected transcripts
  cpython/                    15 CPython v3.9.6 unittest files (88 tests)
bench/
  benchmarks.py               Pure-Python benchmark kernels
  run_bench.py                Timing harness comparing against CPython
  workloads.py                Realistic ML/data-analysis/graphics/regex workloads
  run_workloads.py            Fresh-process timing harness for realistic workloads
docs/
  EMBEDDING.md                How to embed pythonplon in Blood apps
  REPL.md                     Interactive REPL behavior, architecture, testing and status
  CONFORMANCE.md              Evidence log: conformance results, benchmarks, optimization rounds
  repl/                       Captured PTY transcript, raw bytes, HTML and PNG evidence
  formal/PROOFS.md            Formal specification, invariants and proofs
  adr/                        Architecture decision records
```

See [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/adr](docs/adr) for the hexagonal design, dependency
rules and key decisions.

## Development

Requires Blood 0.0.30 (pinned in `package.blood` and `scripts/blood-toolchain.env`) and Clang 16+ (Clang 18+ or Apple Clang 17+ on non-Windows arm64).

```sh
blood test                      # Blood unit tests (96 tests across lexer/parser/embedding/REPL/editor/language)
blood check                     # type/ownership/failure checking
blood lint                      # 0 errors, 0 warnings (advice-only; embedding API exports allowed in blood-lint.json)
blood build pythonplon.cli.main -o ./pythonplon
python3 tests/tools/oracle.py --bin ./pythonplon      # differential conformance vs CPython 3.9
python3 tests/tools/cpython_tests.py --bin ./pythonplon # CPython v3.9.6 test subset
python3 tests/tools/oracle.py --write-expected        # regenerate expected transcripts (oracle)
python3 bench/run_bench.py --runs 5                   # kernel performance comparison vs CPython
python3 bench/run_workloads.py --runs 5               # realistic workload comparison vs CPython
python3 tests/tools/repl_conformance.py --bin ./pythonplon  # REPL pipe scenarios vs CPython
python3 tests/tools/repl_pty.py --bin ./pythonplon          # real PTY REPL + stream checks
blood run pythonplon.examples.embed_demo.main         # embedding demo
```

## Status and known limitations

- Differential conformance: **39 / 39** corpus files pass (~2575 individual checks): all tier-1
  (15/15), tier-2 (12/12) and tier-3 (12/12) files, including generators (`yield`, `send`, `throw`,
  `close`, `yield from`, lazy generator expressions), `contextlib` (`contextmanager`, `suppress`),
  complex numbers (`1j` literals, arithmetic, constructor/string parsing, repr/format, `cmath`) and
  async/await (coroutines, awaitables, async generators `asend`/`athrow`/`aclose`, `async for`,
  `async with`, async comprehensions/generator expressions and a concurrent cooperative
  `asyncio` event loop), `t3_stdlib_and_language_gaps.py` (76 checks covering the stdlib,
  language and real OS-thread completion work), and `t3_stdlib_os_io_re.py` (118 checks covering
  os/io/re plus csv/StringIO fast-path edge cases and `%` formatting). The REPL additionally has
  **50 / 50** differential pipe scenarios (`tests/tools/repl_conformance.py`) and **7 / 7** real-PTY
  checks (`tests/tools/repl_pty.py`, including a full captured visual transcript, redirected-
  stderr raw-editor `/dev/tty` and stdout-fallback checks, a script-mode SIGINT check, and an
  editor/completion/paste/interrupt/input/streaming session).
- Standard library: the CLI discovers the host Python 3.9 `Lib/` tree (or `PYTHONPLON_PATH` /
  `PYTHONPLON_STDLIB`), recursively parses imported `.py` files into the shared arena, and runs
  real stdlib modules such as `functools`, `copy`, `types`, `abc`, `weakref`, `reprlib`, `heapq`,
  `bisect`, `operator`, `keyword`, `__future__`, `collections` internals, `contextlib`, `json`,
  `textwrap`, `logging`, `argparse`, `pathlib`, `shutil`, `tempfile`, `decimal`, `fractions`,
  `statistics`, `uuid`, `enum`, `typing` and `dataclasses`. Missing C-backed or platform modules are
  replaced by embedded Python shims (`itertools`, `_thread`, `_weakref`, `_abc`, `_collections`,
  `collections.namedtuple`, `gc`, a `unittest` test harness, `test.support`, `re`, `io`,
  `os`/`posixpath` over host filesystem/descriptors, `socket`, `subprocess`, `sqlite3`, `hashlib`,
  `base64`, `struct`, `array`, `zlib`, `csv`, `codecs`, `cmath`, `asyncio`, `inspect`, `random`,
  `errno`, `atexit`, `contextvars`, `logging` dependencies and more). `eval`/`exec`/`compile`,
  relative/package imports, `sys.path`, `sys.modules`, `__import__`, star imports and `__main__`
  module registration are implemented.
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
  really wait for that duration using `std.sys.Clock.sleep` slices (checking the VM wall-clock
  deadline and charging the step budget), and timers fire in real deadline order while other
  tasks continue to be scheduled cooperatively.
- The `time` shim provides real monotonic/perf-counter clocks (`std.perf.now_ns`), real sleeping
  (`time.sleep`), UTC wall-clock `time.time()`/`time.time_ns()`, and calendar functions
  (`gmtime`/`localtime`/`strftime`/`strptime`/`mktime`/`asctime`/`ctime`/`struct_time`/
  `clock_gettime`/`get_clock_info`): the CLI captures `std.time.wall_ns()` once at startup and
  feeds it into the VM wall-clock base (the monotonic intrinsic advances it in real time
  thereafter). Embedded hosts can pass a real wall clock with
  `pythonplon.app.run_source_with_wall_clock` / `run_string_with_wall_clock` using
  `std.time.wall_ns()`; plain `run_string` without a supplied wall clock keeps the epoch-offset
  monotonic fallback.
- `re` is a pure-Python backtracking engine shim (literals, classes, quantifiers, groups,
  backreferences, anchors, lookaround, inline/scoped flags, bytes patterns, `sub`/`split`/
  `findall`/`finditer`/`scanner`, cache) with a native token-VM fast path for a validated common
  subset (literal/class/repeat/groups/anchors) and native group extraction; unsupported constructs
  and bytes/non-ASCII inputs fall back to the Python matcher. It does not implement locale-specific
  regex behavior.
- `io` (StringIO, BytesIO, FileIO, Buffered*/TextIOWrapper, `open`, `io.open`) and `os`/`os.path`
  use real host backends (`domain/host_fs.blood` + `std.sys.Fs`): `open` reads/writes actual files,
  `os.listdir/mkdir/makedirs/remove/rmdir/rename/stat/lstat/symlink/readlink/utime/walk`,
  `os.open/read/write/lseek/fstat/close/fdopen` (host-path fd table), `getcwd/chdir`, and `os.path`
  reflect host directories. `os.environ` is seeded by the CLI adapter from host `std.sys.Env`
  into `Program.env_vars` (`domain/host_env.blood`); embedded runs use deterministic defaults
  unless the host populates the snapshot. `os.chdir` tracks per-interpreter cwd while native
  paths resolve absolute; `os.symlink`/`os.utime` use `std.sys.Fs`; `os.stat` follows symlinks and
  `os.lstat` does not; `OSError` carries `errno`/`filename`. `subprocess` runs real processes
  through `std.sys.Process` (`run`, `Popen`, `check_output`, `call`, `shell=True`) and `socket`
  supports real TCP via `std.sys.Net`, also backing `asyncio.open_connection`/`start_server`
  stream reader/writer pairs. `os.urandom` uses `std.sys.Random`; `os.getpid` reports a
  sandbox-virtual pid (1) and `os.kill` uses the guarded `std.sys.Process`; internal
  `__pythonplon_*` host builtins are hidden from user modules/`builtins`/eval (visible only to
  shim modules); `os.chmod`/`lchmod` invoke host chmod; `os.pipe` is an in-process byte
  stream with real write/read/close semantics. `sqlite3` delegates SQL execution to the host
  `sqlite3` CLI. `ctypes` provides the data-model types (`sizeof`, `Structure`/`Union`, arrays,
  buffers, pointers) while `CDLL` reports dynamic loading unsupported. `os.times` and signal
  handler registration remain lightweight shims. `io`/`os` errors map `std.sys.IoError` kinds to
  FileNotFoundError/FileExistsError/IsADirectoryError/NotADirectoryError/PermissionError/OSError;
  Python-raised errors may lack `.errno`/`.filename`.
- Executing Python code requires the `std.sys.Fs`, `std.sys.Process`, `std.sys.Net`,
  `std.sys.Random` and `std.sys.Threads` capabilities because any call can reach `open`/`os`,
  `subprocess`, `socket`, `urandom` or `threading`; `main` auto-wires the default layers, while
  tests/embedded hosts declare the runtime layers in `provide` (e.g. `provide {
  std.sys.SystemFs, std.sys.SystemProcess, std.sys.Net.Live, std.sys.Random.Live,
  std.sys.Threads.Live }`; `SystemEnv` is only needed by hosts that snapshot host environment).
- `_thread`/`threading` and `concurrent.futures.ThreadPoolExecutor` run on **real OS threads**
  spawned through `std.sys.Threads`. The shared interpreter state is handed between OS threads
  with a GIL-like ownership swap (`Vm.thread_holder`, `Vm.placeholder`), so only one thread
  executes Python at a time (matching CPython 3.9's GIL) while blocking operations
  (`time.sleep`, lock/condition/event waits, `Thread.join`, I/O) release the VM and let other
  threads run concurrently. `get_ident`/`get_native_id` report real OS thread ids; locks,
  `RLock`, `Condition`, `Event`, `Semaphore`, `Barrier`, `Queue`, `local`, daemon flags,
  `excepthook`, thread registry (`active_count`/`enumerate`/`current_thread`) and `Thread.join`
  work. Pure CPU-bound thread targets (functions whose AST only uses parameters/locals,
  literals, operators, control flow and safe builtins such as `range`, `len`, `sum`, `print`,
  with no global/nonlocal access, attributes, subscripts, lambdas or dynamic eval) are classified
  by a conservative static purity pass and run on a deep-cloned private `Vm` without the GIL, so
  independent CPU-bound threads execute truly in parallel (output is merged back on completion).
  Threads sharing mutable Python state remain GIL-serialized to preserve Python shared-object
  semantics.
- Execution is bounded through `pythonplon.app.run_*_with_limits(max_steps, timeout_ms)` and CLI
  `--max-steps` / `--timeout-ms`, raising `TimeoutError` and returning exit code 1. There is not
  yet a cross-thread cancel flag or host interrupt hook.
- Not fully implemented or limited: `asyncio` remains a single-threaded cooperative loop
  (streams/`start_server` work through polling `std.sys.Net`, but there is no
  `run_in_executor` worker pool and `to_thread` runs synchronously); `ctypes` supports data-model
  types/layout but not dynamic library calls; C-extension modules such as `_sqlite3`, `_ssl`,
  `_lzma`, `_bz2`, `_decimal` C engine and `_sre` are not supported (pure-Python shims cover
  common APIs instead, and `sqlite3` uses the host CLI); no garbage collector (arenas are
  append-only, cycles are never reclaimed); Unicode case/category support covers ASCII, Latin,
  Greek, Cyrillic, common punctuation/digits and CJK ranges but is not a complete Unicode
  database; recursion limit around ~900 Python frames; Windows `msvcrt`/`winreg` are not
  implemented (`ntpath` works); and a handful of minor edge semantics are listed in
  `docs/CONFORMANCE.md`.
- See `docs/CONFORMANCE.md` for exact numbers and `docs/formal/PROOFS.md` for formally stated
  invariants and proof sketches.

## CI/CD, Release Executables & Docker

- **PR & `main` CI** (`.github/workflows/ci.yml`): runs `blood check`, `blood lint`, `blood test`,
  the differential conformance oracle (`oracle.py`), the CPython v3.9.6 unittest suite
  (`cpython_tests.py`), and pipeline/script checks in Stage 1. Once Stage 1 passes, Stage 2 builds
  and smoke-tests portable release executables for all 5 main OS/architecture targets plus
  multi-arch Docker images, gated by a single required `CI Gate` check:
  - **Linux (`linux-x86_64`, cross-compiled `linux-arm64`)**: built inside a pinned Debian 12
    Bookworm container (`glibc 2.36` / `GCC 12`, `BLOOD_CPU=generic`, no `DT_RELR`) with ELF/ABI
    gates and native + `qemu-aarch64` smoke tests (`scripts/build-linux.sh`).
  - **macOS (`macos-arm64`, cross-compiled `macos-x86_64`)**: built on `macos-15`, stripped
    (`strip -x`), ad-hoc signed (`codesign`), verified for system-only dylibs, and smoke-tested
    natively and under Rosetta 2 (`scripts/build-macos.sh`).
  - **Windows (`windows-x86_64`)**: cross-emits MSVC LLVM IR on Linux (`scripts/emit-windows-ir.sh`),
    compiles and links with `clang.exe` + `lld-link.exe` against MSVC CRT on `windows-2025`, verifies
    PE32+ x64 headers and strict Windows/MSVC DLL imports, and runs live smoke tests + Tier-1
    conformance (`scripts/build-windows.ps1`).
  - **Unified checksums**: deterministic archives (`.tar.gz` / `.zip` via `scripts/package-archive.py`)
    plus verified `SHA256SUMS.txt` (`scripts/make-checksums.sh`).
- **Releases & GHCR publishing** (`.github/workflows/release.yml`):
  - Pushing to `main` publishes multi-arch (`linux/amd64`, `linux/arm64`) Docker images (`:main`,
    `:edge`, `:sha-<short>`, plus `-slim` variants) to `ghcr.io/<owner>/pythonplon`.
  - Pushing a semver tag `vX.Y.Z` (matching `package.blood`) publishes an immutable GitHub Release
    with all 5 OS archives + `SHA256SUMS.txt` and multi-arch GHCR images (`:X.Y.Z`, `:X.Y`,
    `:latest`, `:X.Y.Z-slim`, `:X.Y-slim`, `:slim`) with SBOM and SLSA provenance attestations.
- **Docker usage**:
  - Default image (`gcr.io/distroless/cc-debian12:nonroot`, UID `65532:65532`, bundled pure-Python
    3.9 stdlib, no shell):
    ```sh
    docker build -t pythonplon .
    docker run --rm pythonplon -c "print(sum(i * i for i in range(10)))"
    docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges \
      --tmpfs /tmp:rw,noexec,nosuid,mode=1777,size=64m --network=none \
      -v "$PWD:/work:ro" pythonplon script.py arg1
    ```
  - Slim image (`debian:bookworm-slim`, non-root `65532:65532`, stripped of SUID/SGID binaries,
    includes `/bin/sh` and `sqlite3` CLI):
    ```sh
    docker build --target runtime-slim -t pythonplon:slim .
    ```

## License

See the repository root for project licensing details.
