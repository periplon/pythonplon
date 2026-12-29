# Interactive REPL

pythonplon provides a Python 3.9.6-style interactive read-eval-print loop with a persistent
`Program` arena and a single live `Vm` across inputs.

## Starting it

```sh
./pythonplon                 # REPL when stdin is a TTY; stdin-as-script when piped
./pythonplon -i              # force the interactive loop (even with piped stdin)
./pythonplon -i script.py    # run script.py, then continue interactively with its globals
./pythonplon -i -c "x = 4"   # run -c code, then continue interactively with its globals
./pythonplon -q              # suppress the startup banner
```

When no script or `-c` is given and stdin is not a TTY, pythonplon reads stdin as a script
(filename `<stdin>`, `sys.argv == [""]`), matching `python3`. `-` explicitly reads stdin as a
script. `--max-steps N` and `--timeout-ms N` apply to each interactive entry (the step budget is
reset per entry) or to the batch script.

Banner and prompts are written to stderr (matching CPython); expression results and `print()`
output go to stdout. The interactive loop is implemented in `src/adapters/repl.blood` over the
application session in `src/application/repl.blood`.

## Behavior

- Default prompts are `>>> ` and `... `, stored in `sys.ps1` and `sys.ps2` in interactive mode;
  assigning `sys.ps1 = '>> '` changes the next prompt immediately.
- **Expression display**: every top-level expression statement is displayed with `repr`, including
  multiple expressions on one line (`1; 2` prints `1` then `2`), `print(3); 4` (`3` then `4`), and
  expressions at top level inside `if`/`for` blocks. `None` is suppressed. Expressions inside
  function, class, comprehension and dynamic `eval`/`exec` environments are not displayed.
- **`_`**: the last displayed non-`None` value is bound as `builtins._` (and updated on a
  materialized `builtins` module); assignments, `None`, and exceptions leave it unchanged.
- **Multiline input**:
  - compound statements (`def`, `class`, `if`/`elif`/`else`, `for`, `while`, `try`/`except`/
    `else`/`finally`, `with`, `async`, decorators) wait for an empty line (`\n`/`\r\n`), matching
    CPython interactive single mode; a line containing only spaces is not a terminator; an
    unindented second statement before the empty line reports `SyntaxError` like CPython;
  - open `()[]{}` brackets, unterminated triple-quoted strings and trailing backslash line
    continuations keep prompting `... `; blank lines inside brackets/triple strings do not
    terminate; comment-only lines inside a compound block do not terminate;
  - invalid input such as `1 +` or an unterminated single-quoted string fails immediately and
    returns to the primary prompt.
- **Errors**: syntax errors, indentation errors, runtime exceptions, and display/repr errors are
  printed to stderr; the session stays alive with its globals, functions, classes and imported
  modules intact. The formatted traceback identifies `<stdin>` and the entry-local line number.
- **Modules and imports**: all embedded shims are registered at session startup, and each parsed
  entry with static imports runs the stdlib module loader for that entry before execution.
  `import math`, `json`, `collections`, `functools`, `csv`, `io`, etc. work in any later entry;
  module objects and `sys.modules` persist across entries.
- **Exit**: `exit()`/`quit()` accept an optional positional code or `code=` keyword and reject
  extra arguments; `sys.exit` accepts at most one positional argument and no keywords;
  `exit()`/`quit()`/`sys.exit(n)`/`raise SystemExit(n)` terminate the session with the
  corresponding status (`SystemExit("message")` prints the message and exits 1; oversized integers
  use status 255 without a message). A caught `SystemExit` inside user `try`/`except` does not
  terminate. EOF at the primary prompt exits 0; EOF during an incomplete continuation reports the
  error, returns to the primary prompt, then exits 0 on the next EOF.
- **Info objects**: `help()`, `copyright`, `credits`, and `license` are available in interactive
  sessions (and globally as builtins).
- Interactive metadata: `__name__ == "__main__"`, `sys.argv == [""]` for a bare REPL;
  `__file__` is omitted for `<stdin>`/`<string>`; with `-i script.py` it exists during the script
  and is removed before the interactive loop (matching CPython 3.9.6); `sys.path` includes the
  current directory or script directory from the CLI module roots (relative scripts include
  `.`).

## Session and synchronization architecture

`ReplSession` owns `prog: Program` and `vm: Vm`:

1. `repl_parse` dry-runs `parse_source` on a fresh program to classify syntax errors without
   mutating the live arena; on success it calls `vm_align_program` (padding `Program` symbol/string/
   byte tables with VM entries created by earlier `eval`/`exec`), `parse_into` on the persistent
   `Program`, and `vm_sync_program` to mirror new tables back into the VM.
2. The adapter runs `load_module_tree_for_block` for entries containing static imports; loaded
   modules append AST nodes/tables to the same `Program`.
3. `repl_exec_block` synchronizes again, resets transient VM state and the per-entry step/time
   budget, enables `Vm.repl_echo`, executes the entry's `Block` in environment 0 with
   `exec_program_block`, drains `vm.out`/`vm.err_out`, restores state, and catches `PyErr` to
   format errors or detect `SystemExit`.
4. `repl_close` disposes the VM (`vm_dispose`), joining any worker threads and releasing the
   thread-safe holder.

The same alignment helpers now back dynamic `eval`/`exec` (`domain/runtime_eval.blood`), fixing
repeated dynamic string/bytes constant pools (regression checks in `t3_stdlib_and_language_gaps.py`
and `repl_tests.blood`).

## Testing and visual evidence

```sh
python3 tests/tools/repl_conformance.py --bin ./pythonplon   # 34 pipe/scripted scenarios
python3 tests/tools/repl_pty.py --bin ./pythonplon \
    --visual-out docs/repl                                   # real PTY + stream split checks
```

`repl_pty.py` checks three real-terminal cases: a full-PTY visual session, a split-stream TTY
session (stdout/stderr captured separately), and Ctrl-D EOF exit. It waits for each prompt and
records the raw bytes, normalized transcript and syntax-coloured HTML in
`docs/repl/repl-session.{raw,txt,html}`; `--png` renders the HTML to
`docs/repl/repl-session.png` with headless Chrome/Chromium and fails loudly if no browser is
available. The raw PTY bytes contain no ANSI styling: colours in the screenshot are a rendering
of the captured transcript, not emitted by the interpreter. The session exercises persistence,
multiline `def`, expression display, `_`, custom `sys.ps1`, traceback recovery and `SystemExit`.

## Known limitations

- The interpreter has no readline layer: terminal canonical line editing (backspace, erase, echo)
  works through the OS, but arrow-key history, cursor movement, tab completion and multi-line paste
  editing are not implemented. Prompts and outputs are written with `std.sys.Stdio`.
- `input()` / `sys.stdin.readline()` remain stubs in the core interpreter (`builtin_input` gets an
  empty line from `sys.stdin`); REPL line reading does not feed `sys.stdin`.
- Ctrl-C is not intercepted by the REPL while Python code is evaluating (the VM has no
  signal/cancel hook); terminal Ctrl-C uses the OS default.
- Output printed inside a long-running entry is captured in `vm.out` and flushed when the entry
  completes, so streaming output between prompts is buffered per entry.
- Tracebacks are single-frame summaries (file/line/exception) because the evaluator does not keep
  a Python frame stack; syntax-error diagnostics omit CPython's source caret.
- Dynamic functions created by `exec()`/`eval()` use a snapshot of the `Program` arena taken at
  that call; a dynamic function that later calls a main-program function defined in a newer REPL
  entry is not supported.
- `sys.displayhook` overrides are ignored by the REPL display path; `help(x)` is a minimal
  type-based stub; `credits`/`license` texts are abbreviated; prompt values other than `str` fall
  back to the default prompt; `sys.path[0]` is `.` for bare REPL instead of `''`.
