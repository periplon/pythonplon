# ADR 0001: Hexagonal architecture with a pure core

## Status
Accepted

## Context
pythonplon must run as a CLI and be embeddable in other Blood applications. The Blood compiler
enforces capability/service use (`needs { std.sys.* }`), which naturally supports separating pure
logic from host effects.

## Decision
- `src/domain/` contains the entire language implementation and uses no host services and no I/O.
  Output is captured into buffers on `Vm` (`out`, `err_out`).
- `src/application/` exposes use cases as pure functions: `run_source`, `run_string`,
  `run_embedded`, `run_with_bindings`, returning an `Outcome` with captured streams and exit code.
- `src/ports/` declares the `SourceLoader` service port for obtaining program text.
- `src/adapters/` implements the port (`SourceLoader.Live` via `std.sys.Fs`) and the CLI
  (`pythonplon.cli.main`), which is the only place that reads argv/files and writes stdio.

## Consequences
- Embedders need no capability grants to run Python code; they receive results by value.
- The core is directly unit-testable without filesystem or stdio fixtures.
- Failure values (`PyErr`) cross the domain boundary; adapters translate them to exit codes and text.
