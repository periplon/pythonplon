# pythonplon architecture

pythonplon is a Python 3 interpreter written in Blood. It follows **hexagonal architecture
(ports & adapters)**, **clean-code** boundaries and **SOLID** class/function design.

```
                 +-----------------------------------------------+
   outside  ---> |  adapters/  (CLI, file system, stdio)          |
                 +----------------------+------------------------+
                                        | implements ports, calls
                                        v
                 +-----------------------------------------------+
                 |  ports/  (services: SourceLoader, HostGuard) |
                 +----------------------+------------------------+
                                        | used by
                                        v
                 +-----------------------------------------------+
                 |  application/  (Interpreter + ReplSession)    |
                 +----------------------+------------------------+
                                        | orchestrates
                                        v
                 +-----------------------------------------------+
                 |  domain/  (language core)                     |
                 |  lexer -> ast -> parser -> vm -> eval         |
                 |  value, ops, format, builtins, methods        |
                 |  runtime may declare std.sys.Fs for host I/O  |
                 +-----------------------------------------------+
```

## Dependency rule

Dependencies point **inward** only:

- `domain/` lexing, parsing, AST/VM arenas and most helpers are pure. Because Python programs can
  execute `open`/`os`/`io`, `subprocess`, `os.environ` or `socket`, the runtime call graph
  (`call_builtin` through evaluator/call functions) and the host bridges in `domain/host_fs.blood`,
  `domain/host_proc.blood`, `domain/host_net.blood`, `domain/host_random.blood` and
  `domain/host_thread.blood` declare `needs { std.sys.Fs, std.sys.Process, std.sys.Net,
  std.sys.Random, std.sys.Threads }`; output is still captured in
  `Vm.out`/`err_out`, errors are values (`PyErr`). Pure functions (`parse_source`, `vm_init`) stay
  service-free.
- `application/` depends on `domain/` and exposes the embedding API (`Outcome`, `Binding`,
  `run`, `run_program_with`, `run_source`, `run_string`, `run_embedded`, `run_with_bindings`) and
  the persistent REPL session (`ReplSession`, `repl_open`, `repl_parse`, `repl_exec_block`,
  `repl_close`), which requires `std.sys.{Fs,Stdio,Process,Net,Random,Threads,Clock}` plus
  `HostGuard` and `Interrupts` for host access; a host `main` auto-wires the default layers (see
  `docs/EMBEDDING.md`, `docs/REPL.md`).
- `ports/` contains narrow services (`SourceLoader`, `HostGuard`, `Interrupts`) that the outside
  world implements or overrides.
- `adapters/` touch `std.sys.{Fs, Stdio, Env, Clock, Process, Net}` and process exit codes; the
  CLI (`cli.blood`) and REPL loop (`repl.blood`) drive `std.sys.Stdio` while keeping program output
  on stdout and prompts/banner/errors on stderr; the `os`/`io`/`subprocess`/`socket`/`os.environ`/
  `threading` shims sit on the host bridges in `domain/host_*.blood`; the CLI snapshots
  `std.sys.Env` into `Program.env_vars` for `_vfs.environ`.

## Domain modules (single responsibility each)

| Module | Responsibility |
|---|---|
| `domain/value.blood` | `Value` (a 16-byte `Copy` tagged union), type tags, truthiness, type names |
| `domain/error.blood` | `PyErr`, exception kind identifiers, traceback formatting |
| `domain/token.blood` | token kinds and spans |
| `domain/lexer.blood` | Python tokenizer: indentation, literals, operators, comments, line joins |
| `domain/ast.blood` | arena node definitions (`Program`, `Expr`, `Stmt`, operator enums) |
| `domain/parser.blood` | recursive-descent statements + Pratt expressions |
| `domain/vm.blood` | heap arenas (`Vm`): strings, bytes, lists, tuples, dicts (+ hash index), sets, bigints, funcs, classes, instances, envs, supers, iterators |
| `domain/bigint.blood` | arbitrary-precision signed integers (limbs, add/sub/mul, floor divmod, pow, shifts, bit ops, isqrt, conversions) |
| `domain/complex.blood` | complex arena values, arithmetic/pow, string parsing, CPython-compatible repr, `cmath` support |
| `domain/ops.blood` | Python semantics for arithmetic (with bigint promotion), comparison, truthiness, membership, hashing |
| `domain/attr.blood` | attribute/descriptor protocol, `super`, class MRO lookup, subscript/slice get/set/del, dict/set storage |
| `domain/format.blood` | `repr`, `str`, float shortest round-trip, format-spec mini-language, `str.format`, `%` formatting |
| `domain/eval.blood` | evaluator: `exec_block` / `eval_expr`, control flow as `Flow` values, locals analysis, exception chaining |
| `domain/call.blood` | function/class invocation, argument binding, metaclass protocol, `__new__`/`__init__`, decorators |
| `domain/builtins.blood` | builtin functions, class constructors, math builtins, exception hierarchy registration |
| `domain/methods*.blood` | builtin methods per receiver type (`str`, `list`/`tuple`/`dict`/`set`/`int`/`float`, `bytes`/`bytearray`) and method tables |
| `domain/iter.blood` | iteration protocol: `iter`/`next`, ranges, dict views, lazy `map`/`filter`/`zip`/`enumerate`, iterators |
| `domain/generators.blood` | generator AST compiler (`GenCode`/`Op`), resumable stack machine (`GenObj`, `gen_resume`), `send`/`throw`/`close`, `yield from`, lazy genexprs |
| `domain/async_runtime.blood` | coroutine driving, awaitable protocol, async generators, async iteration helpers |
| `domain/contextlib.blood` | `contextlib.contextmanager` decorator and `suppress` built-ins |
| `domain/modules.blood` | pure built-in modules (`math`, `sys`, `builtins`), file-module importer (`__import__`, relative/star imports, live module envs, `sys.modules`) |
| `domain/imports.blood` | pure AST walker collecting static imports; embedded shim module registry |
| `domain/runtime_eval.blood` | runtime `eval`/`exec`: parses dynamic source into an aligned/extended program arena stored on `Vm` |
| `domain/repl_input.blood` | pure REPL input-completeness policy (compound statements, brackets, triple strings, backslash, blank/comment lines) |
| `domain/host_fs.blood` | `std.sys.Fs`-backed native filesystem builtins for `open`/`os`/`io` (`read/write/exists/list/stat/lstat/remove/rmdir/rename/mkdir/makedirs/resolve/readlink/symlink/utime`) |
| `domain/host_proc.blood` | `std.sys.Process`-backed process execution builtins for `subprocess` and `os.getpid` |
| `domain/host_env.blood` | `std.sys.Env`-backed environment enumeration for `os.environ` |
| `domain/host_net.blood` | `std.sys.Net`-backed TCP socket builtins for `socket` and `asyncio` streams |
| `domain/host_random.blood` | `std.sys.Random`-backed cryptographic bytes for `os.urandom` |
| `domain/host_thread.blood` | `std.sys.Threads`-backed real OS threads and VM GIL/handoff for `_thread`/`threading` |
| `domain/shims.blood` | embedded Python sources for C-backed/standard shims (`itertools`, `re`, `io`, `os`/`posixpath`+host-backed `_vfs`, `socket`, `subprocess`, `sqlite3`, `hashlib`, `struct`, `array`, `zlib`, `csv`, `cmath`, `asyncio`, `unittest`, `logging`, `random`, `pathlib` deps, ...) |
| `adapters/stdlib_loader.blood` | filesystem BFS loader that parses imported stdlib `.py` files into the `Program` arena (including per-REPL-entry blocks) |
| `domain/repl_editor.blood` | pure raw-line editor state machine (grapheme cursor/edit, kill ops, history, multiline layout) |
| `domain/repl_complete.blood` | pure side-effect-free tab-completion query over VM env/class/module arenas |
| `domain/io_bridge.blood` | VM I/O bridge protocol (`IoOp`/`IoRequest`/`IoReply`, capture vs streaming `VmIo`) |
| `ports/interrupts.blood` | `Interrupts` port + default `Off` layer; interactive `Watch` layer in `adapters/repl_signals.blood` |
| `adapters/repl_editor.blood` | raw-terminal key parser, ANSI redraw, completion list, terminal restore |
| `adapters/repl_signals.blood` | scoped SIGINT watcher layer feeding VM interrupt checkpoints |
| `adapters/repl.blood` | scoped I/O pump task, prompt/banner loop, raw/canonical line dispatch, per-entry module loading, recovery/exit dispatch |

## Key design decisions

- **Index-heap value model** (`ADR 0002`): `Value` is `Copy` and holds `u32` indices into typed
  arenas on `Vm`. Python reference semantics (mutable aliasing, closures sharing cells, classes)
  fall out naturally, and passing values is a register copy.
- **Arena AST + tree-walking evaluator** (`ADR 0003`): the parser fills an `Expr`/`Stmt` arena;
  `eval` borrows the `Program` immutably and mutates `Vm` separately, which satisfies Blood's
  ownership rules without cloning the tree. Generator functions are compiled on first call to a
  small stack-machine bytecode (`generators.blood`) so they can suspend/resume while preserving
  locals, operand stack, try/finally state and delegation; normal functions stay tree-walked.
- **Errors as failure values**: every evaluator step returns `fails { PyErr }`; Python
  `try/except` maps to Blood `catch`. No panics on valid or invalid user programs.
- **Capability-explicit core**: lexer/parser/AST/VM setup are pure; host-accessible execution
  declares the four capabilities; output is captured and tests assert on the transcript, adapters
  print it.

## Evidence-based iteration

1. `blood test` unit tests per module (sibling `*_tests.blood`).
2. Differential conformance: `tests/conformance/*.py` run under CPython 3.9 (oracle) and under
   `./pythonplon`; transcripts must match byte for byte (`tests/tools/oracle.py`).
3. Benchmarks: `bench/` measures wall time / throughput against CPython; every optimization is
   kept only when the measured delta is beyond noise (see `docs/CONFORMANCE.md`).
4. Formal invariants and proofs: `docs/formal/PROOFS.md`.
5. Interactive REPL evidence: `tests/tools/repl_conformance.py` (differential pipe scenarios),
   `tests/tools/repl_pty.py` (real PTY + stream-split checks and visual capture in `docs/repl/`).
