# Embedding pythonplon in Blood applications

`pythonplon` is built as a library-first interpreter. Lexing, parsing, VM arenas and helpers are
pure, while execution that may run `open`/`os`/`io`, `subprocess`, `os.environ`, `socket`, or
threads declares the `std.sys.{Fs,Process,Net,Random,Threads,Clock}` and `pythonplon.ports.HostGuard`
capabilities. `pythonplon.app` exposes the embedding surface as plain Blood functions, capturing
stdout/stderr into buffers and returning them to the host.
In a `main` entry point the default host layers are auto-wired (`SystemFs`, `SystemProcess`,
`Net.Live`, `Random.Live`, `Threads.Live`, `Clock.Live`) alongside a `HostGuard` layer (e.g.
`pythonplon.ports.HostGuard.Allow` or a custom policy layer); a test or helper host can
`provide { std.sys.Clock.Live, std.sys.SystemFs, std.sys.SystemProcess, std.sys.Net.Live,
std.sys.Random.Live, std.sys.Threads.Live, pythonplon.ports.HostGuard.Allow }`. Host
environment snapshotting is a CLI-adapter concern (`program_set_env`) so embedded runs use
deterministic default environment values unless a host populates `Program.env_vars` or `RunOptions.env_vars`.

## Public API (`pythonplon.app`)

```blood
namespace pythonplon.app

pub struct Outcome {
    stdout: str
    stderr: str
    exit_code: u8
}

pub enum Binding {
    Str { value: str }
    Int { value: i64 }
    Float { value: f64 }
    Bool { value: bool }
    None
    BigInt { value: str }
}

pub struct EmbeddedOutcome {
    outcome: Outcome
    globals: Vec<(str, Binding)>
}

pub struct RunOptions {
    filename: str = "<string>"
    argv: Vec<str> = Vec.new()
    bindings: Vec<(str, Binding)> = Vec.new()
    max_steps: u64 = 0
    timeout_ms: u64 = 0
    wall_ns: Option<i64> = .None
    guard_channel: str = ""
    env_vars: Vec<(str, str)> = Vec.new()
}

pub fn run(source: str, opts: RunOptions) -> EmbeddedOutcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_program_with(prog: Program, opts: RunOptions) -> EmbeddedOutcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_source(source: str, filename: str, argv: Vec<str>) -> Outcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_string(source: str) -> Outcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_embedded(source: str, bindings: Vec<(str, Binding)>) -> EmbeddedOutcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_with_bindings(source: str, filename: str, argv: Vec<str>, bindings: Vec<(str, Binding)>) -> EmbeddedOutcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_source_with_limits(source: str, filename: str, argv: Vec<str>, max_steps: u64, timeout_ms: u64) -> Outcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_source_with_limits_channel(source: str, filename: str, argv: Vec<str>, max_steps: u64, timeout_ms: u64, guard_channel: str) -> Outcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_string_with_limits(source: str, max_steps: u64, timeout_ms: u64) -> Outcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
pub fn run_program_with_limits(prog: Program, filename: str, argv: Vec<str>, max_steps: u64, timeout_ms: u64) -> Outcome needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }
```

- `source` is Python 3 source text; `filename` is used in `__file__` and error messages.
- `argv` becomes `sys.argv` (pass the script name first, as CPython does).
- `bindings` are injected as module globals before execution: only `str`, `i64`, `f64` and `bool`
  cross the boundary. They appear as ordinary Python variables.
- `EmbeddedOutcome.globals` returns the scalar module globals after execution (int, bool, float,
  str). Other Python values stay inside the interpreter.
- `Outcome.exit_code` is `0` on success, the exit status for `sys.exit(n)`, and `1` for uncaught
  exceptions or syntax errors (the formatted error is in `stderr`).
- `stdout` and `stderr` contain the captured streams; nothing is written directly to the host's
  stdio by the interpreter core. The CLI adapter is the one that writes them out.

## Example host (see `examples/embed_demo.blood`)

```blood
namespace my.host

pub fn main() -> u8 needs { std.sys.Stdio, std.sys.Fs, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard } fails { std.sys.IoError } {
    let bindings: Vec<(str, pythonplon.app.Binding)> = [
        ("tax_rate", pythonplon.app.Binding.Float { value: 0.2 }),
        ("label", pythonplon.app.Binding.Str { value: "Total" }),
    ]
    let source = """
price = 100
total = price * (1 + tax_rate)
print(f"{label}: {total:.2f}")
"""
    let r = pythonplon.app.run_embedded(source, bindings)
    if r.outcome.stdout.len() > 0 { std.sys.Stdio.write_out(r.outcome.stdout)? }
    if r.outcome.stderr.len() > 0 { std.sys.Stdio.eprintln(r.outcome.stderr) }
    r.outcome.exit_code
}
```

Run it from this repository:

```sh
blood run pythonplon.examples.embed_demo.main
# Total: 120.00
# host saw last_total == 120.0
```

## Using pythonplon from another package

Add pythonplon as a dependency in the host package manifest:

```blood
Package {
    name: "host"
    entry: "host.main"
    deps: [Dep { name: "pythonplon", source: .Path { path: "../pythonplon" } }]
}
```

Then call `pythonplon.app.run(...)` or `run_source(...)` / `run_embedded` / `run_with_bindings`; the host's
`main` adds `needs { std.sys.Fs, std.sys.Stdio, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts }`
(auto-wired to the default layers) so Python `open`/`os`/`io`/`subprocess`/`os.environ`/`socket`/
`urandom` can access the host subject to the active `HostGuard` policy. In tests, wrap the call in
`provide { pythonplon.ports.Interrupts.Off, std.sys.Stdio.Null, std.sys.Clock.Live, std.sys.SystemFs,
std.sys.SystemProcess, std.sys.Net.Live, std.sys.Random.Live, std.sys.Threads.Live,
pythonplon.ports.HostGuard.Allow }`. Use `RunOptions` or `run_string_with_limits` /
`run_source_with_limits` to cap steps and wall-clock time.

Embedded capture runs read standard input automatically from the active `std.sys.Stdio` layer when
stdin is not a TTY (for example a `Stdio.Capture` layer with `feed_text`, or a piped host stdin).
`run_source_with_input(source, filename, argv, input_text)`, `run_string_with_input(source, input_text)`
and `run_embedded_with_input(source, bindings, input_text)` override that stream with explicit text.
`input()`, `sys.stdin.readline()`, `read(size)` and `readlines()` consume the text before reporting
EOF.
If the host wants pythonplon to read script files through the `SourceLoader` port, it can use
`pythonplon.ports.SourceLoader` / the `pythonplon.adapters.loaders.SourceLoader.Live` layer, or read
the text itself and pass it to `run_source`.

## Error handling

All interpreter failures are Blood failures values inside the domain (`PyErr`); the embedding API
converts them into `Outcome` fields and never traps on user program errors (except resource limits
such as deeply recursive programs, which report `RecursionError`/`maximum recursion depth exceeded`).
In particular:

- Python syntax errors: `exit_code == 1`, `stderr` contains `SyntaxError: ...` with a line number.
- Uncaught Python exceptions: `exit_code == 1`, `stderr` contains `ExceptionType: message`.
- `sys.exit(n)`: `exit_code == n & 0xFF`, no traceback.
- `raise` of custom `Exception` subclasses, `try/except/finally`, chaining via `raise ... from`,
  generators (`yield`, `send`, `throw`, `close`, `yield from`) and `import contextlib`
  (`contextmanager`, `suppress`) all work as in CPython 3.9 for the supported subset.

## Advanced embedding (lower level)

For hosts that want to inspect or extend the interpreter internals, `pythonplon.domain` exposes:

- `parse_source(source, filename) -> Program fails { PyErr }` (pure)
- `vm_init(prog) -> Vm` (pure)
- `exec_program(prog, mut vm) -> Flow needs { std.sys.Fs, std.sys.Process, std.sys.Net, std.sys.Random, std.sys.Threads, std.sys.Clock, pythonplon.ports.HostGuard, pythonplon.ports.Interrupts } fails { PyErr }`
- `vm_intern`, `env_define`, `new_str`, `sym_name`, `str_content`
- `pythonplon.domain.Value` and the typed heap arenas on `Vm`

`Vm` holds all mutable state (arenas, environments, output buffers); `Program` holds the parsed
Arena AST and is borrowed immutably during evaluation. A host can inject globals with
`vm_intern` + `env_define(0, sym, value)` before calling `exec_program`, and read the captured
output from `vm.out` / `vm.err_out`.

Embedded executions automatically register the pure embedded shim modules (`itertools`,
`collections` fallback/namedtuple, `_thread`, `_weakref`, `_abc`, `_collections`, `gc`,
`unittest`). Filesystem standard-library loading is an adapter concern: the CLI uses
`adapters/stdlib_loader.blood` to parse system `.py` files with `parse_into` +
`program_add_module` before calling `pythonplon.app.run_program` (or
`run_parsed_with_bindings`). A host can do the same to provide its own module tree without
granting host capabilities to the application layer. `eval`/`exec` work in embedded
code by parsing dynamic source into a cloned/extended arena owned by the `Vm`.
Complex numbers (`complex`, literals, arithmetic, `cmath`) and `async`/`await` (coroutines,
async generators, `async for`/`async with`, concurrent cooperative `asyncio`/`inspect` shims)
work in embedded programs as well; `asyncio.run` drives tasks, futures, timers, locks and queues
using a real monotonic clock (`std.perf.now_ns`) and real sleeping for `asyncio.sleep`.
The `re`, `io`, `os`/`os.path`, `codecs`, `socket`, `subprocess`, `sqlite3`, `hashlib`, `struct`,
`array`, `zlib`, `csv`, `time`, `random` and supporting shims are also embedded, so standard
library programs work; file, process, environment and socket operations access the host through
the provided capabilities.
`time.time()`/`time.time_ns()` use a UTC Unix-epoch wall-clock base: the CLI supplies
`std.time.wall_ns()` at startup; embedded hosts that need real UTC wall time can call
`run_source_with_wall_clock(source, filename, argv, std.time.wall_ns())` or
`run_string_with_wall_clock(source, std.time.wall_ns())` (pure `run_string` without a base keeps
the deterministic epoch-offset fallback).

## Embedding tests

`src/application/interpreter_tests.blood` and `examples/embed_demo.blood` cover: stdout capture,
syntax errors, runtime errors with partial output, `sys.exit`, scalar bindings in and out,
`sys.argv`, classes/exceptions/property definitions in embedded code, and float/bool round-trips.
Run with `blood test`.

## Persistent interactive sessions (`ReplSession`)

Hosts that want a persistent interpreter session (for a REPL UI, notebook cell runner, or
incremental tool) can use the session use case directly:

```blood
pub struct ReplSession { /* persistent Program + Vm */ }
pub fn repl_open(move prog: Program, filename: str, argv: Vec<str>, max_steps: u64, timeout_ms: u64) -> ReplSession
pub fn repl_parse(mut s: ReplSession, source: str) -> ReplParseResult
pub fn repl_exec_block(mut s: ReplSession, block: Block, display: bool) -> ReplResult
pub fn repl_close(move s: ReplSession)
```

The host prepares `Program` (module paths, environment snapshot, wall clock) and owns the input
loop/output streams. `repl_parse` appends a complete entry to the shared `Program` arena after
dry-run syntax checking and symbol/constant alignment; `repl_exec_block` executes the returned
`Block` against the persistent VM, returning captured stdout/stderr, an optional stop flag and
`exit_code`. The CLI adapter in `src/adapters/repl.blood` is the reference line-oriented host;
see [REPL.md](REPL.md) for behavior, status and evidence.
