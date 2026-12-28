# ADR 0002: Index-heap, `Copy` value model

## Status
Accepted

## Context
Python values have reference semantics (mutable lists/dicts/instances shared through aliases and
closures), while Blood has affine ownership with no tracing GC and no hidden reference counting for
`Vec`/`str`. Recursive sum types and aliasing through function calls must stay tractable.

## Decision
- `Value` is a `Copy` tagged union whose composite variants carry `u32` indices into typed arenas on
  `Vm`: `strings`, `bytes_objs`, `lists`, `tuples`, `dicts`, `sets`, `funcs`, `classes`,
  `instances`, `bounds`, `iters`, `modules`, `slices`, `ranges`, `envs`, `supers`, `seq_pool`,
  `zip_pool`, `bigs`.
- Passing a `Value` is a register copy; Python aliasing/mutation is expressed by mutating arena
  entries behind a shared index.
- Dicts are insertion-ordered `Vec<(Value, Value)>` entries plus a hash index (`dict_index`,
  `dict_next`, `dict_hashes`) for amortised O(1) lookup while preserving order.
- Strings are stored in a `Vec<str>` arena; bytes/bytearray share `bytes_objs` (mutable through
  `bytearray` instances only).
- `frozenset` and `dict_keys`/`dict_values`/`dict_items` are instances of built-in classes carrying a
  hidden arena index (`_set`, `_dict`), which keeps the single `Value` variant set small while giving
  them distinct type names and protocols.

## Consequences
- No GC: arenas grow monotonically during a run, bounded by the process/session lifetime.
- Cloning Python objects is never required for passing values; only explicit copies allocate.
- Borrow checker friction is resolved with small accessor functions that copy out `Value`s or use
  temporary `take`-like patterns instead of holding borrows across evaluation.
