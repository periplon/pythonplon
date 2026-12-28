# pythonplon architecture

pythonplon is a Python 3 interpreter written in Blood. It follows **hexagonal architecture
(ports & adapters)**, **clean-code** boundaries and **SOLID** class/function design.

```
                 +-----------------------------------------------+
   outside  ---> |  adapters/  (CLI, REPL, file system, stdio)   |
                 +----------------------+------------------------+
                                        | implements ports, calls
                                        v
                 +-----------------------------------------------+
                 |  ports/  (traits: SourceLoader, Reporter)     |
                 +----------------------+------------------------+
                                        | used by
                                        v
                 +-----------------------------------------------+
                 |  application/  (Interpreter use case)         |
                 +----------------------+------------------------+
                                        | orchestrates
                                        v
                 +-----------------------------------------------+
                 |  domain/  (pure language core, zero I/O)      |
                 |  lexer -> ast -> parser -> vm -> eval         |
                 |  value, ops, format, builtins, methods        |
                 +-----------------------------------------------+
```

## Dependency rule

Dependencies point **inward** only:

- `domain/` uses no `std.sys` service and performs no I/O. Every function is pure with respect to
  the outside world: output is captured in a `Bytes` buffer, errors are values (`PyErr`).
- `application/` depends on `domain/` and defines the single use case `run_source`.
- `ports/` contains narrow traits (`SourceLoader`) that the outside world implements.
- `adapters/` is the only place that touches `std.sys.{Fs, Stdio, Env}` and process exit codes.

## Domain modules (single responsibility each)

| Module | Responsibility |
|---|---|
| `domain/value.blood` | `Value` (a 16-byte `Copy` tagged union), type tags, truthiness, type names |
| `domain/error.blood` | `PyErr`, exception kind identifiers, traceback formatting |
| `domain/token.blood` | token kinds and spans |
| `domain/lexer.blood` | Python tokenizer: indentation, literals, operators, comments, line joins |
| `domain/ast.blood` | arena node definitions (`Program`, `Expr`, `Stmt`, operator enums) |
| `domain/parser.blood` | recursive-descent statements + Pratt expressions |
| `domain/vm.blood` | heap arenas (`Vm`): strings, lists, tuples, dicts, sets, funcs, classes, instances, envs |
| `domain/ops.blood` | Python semantics for arithmetic, comparison, indexing, slicing |
| `domain/format.blood` | `repr`, `str`, float formatting (shortest round-trip) |
| `domain/eval.blood` | evaluator: `exec_block` / `eval_expr`, control flow as `Flow` values |
| `domain/builtins.blood` | builtin functions and exception hierarchy registration |
| `domain/methods/*.blood` | builtin methods per receiver type (str, list, dict, set, tuple, int, object) |
| `domain/iter.blood` | iteration protocol: `iter`/`next`, ranges, dict views, iterators |
| `domain/modules/*.blood` | pure stdlib modules exposed as Python modules (`math`, `sys`) |

## Key design decisions

- **Index-heap value model** (`ADR 0002`): `Value` is `Copy` and holds `u32` indices into typed
  arenas on `Vm`. Python reference semantics (mutable aliasing, closures sharing cells, classes)
  fall out naturally, and passing values is a register copy.
- **Arena AST + tree-walking evaluator** (`ADR 0003`): the parser fills an `Expr`/`Stmt` arena;
  `eval` borrows the `Program` immutably and mutates `Vm` separately, which satisfies Blood's
  ownership rules without cloning the tree.
- **Errors as failure values**: every evaluator step returns `fails { PyErr }`; Python
  `try/except` maps to Blood `catch`. No panics on valid or invalid user programs.
- **Pure core**: output is captured; tests assert on the captured transcript, adapters print it.

## Evidence-based iteration

1. `blood test` unit tests per module (sibling `*_tests.blood`).
2. Differential conformance: `tests/conformance/*.py` run under CPython 3.9 (oracle) and under
   `./pythonplon`; transcripts must match byte for byte (`tests/tools/oracle.py`).
3. Benchmarks: `bench/` measures wall time / throughput against CPython; every optimization is
   kept only when the measured delta is beyond noise (see `docs/CONFORMANCE.md`).
4. Formal invariants and proofs: `docs/formal/PROOFS.md`.
