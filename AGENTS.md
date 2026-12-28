# pythonplon

A Python interpreter written in Blood. Hexagonal architecture: `src/domain` is pure and I/O-free,
`src/application` orchestrates use cases, `src/ports` defines boundaries, `src/adapters` talks to the
outside world.

- `blood test` for the inner loop (sibling `*_tests.blood` files).
- `blood check` and `blood lint` before committing.
- `blood build pythonplon.adapters.cli.main -o ./pythonplon` builds the native binary.
- `python3 tests/tools/oracle.py` runs the differential conformance suite against CPython.
