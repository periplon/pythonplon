# CPython test subset

Selected unittest-only test modules from the CPython **v3.9.6** source distribution
(`Lib/test/`), copied unmodified so the conformance evidence is reproducible offline.
They exercise the language core and parts of the standard library that pythonplon runs
from the system Python 3.9 `Lib/` tree plus the compatibility shims described in
`docs/CONFORMANCE.md`.

Run them with:

```sh
blood build pythonplon.cli.main -o ./pythonplon
python3 tests/tools/cpython_tests.py --bin ./pythonplon
```

CPython is licensed under the Python Software Foundation License Version 2; the
individual test files retain their original copyright headers.
