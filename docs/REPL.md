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
  assigning `sys.ps1 = '>> '` changes the next prompt immediately; non-`str` prompt values are
  converted with `str()` like CPython.
- **Line editing** (`src/domain/repl_editor.blood` + `src/adapters/repl_editor.blood`): when
  stdin is a TTY the prompt runs in raw mode with arrow-key history (Up/Down), cursor
  movement (Left/Right/Home/End and Ctrl-A/E/B/F), grapheme-aware UTF-8 editing, Backspace/Delete,
  Ctrl-K/U/W kill operations, Ctrl-L clear, Ctrl-C prompt cancellation and Ctrl-D EOF; raw mode is
  restored before every evaluation. Bracketed paste (`ESC[200~ ... ESC[201~`) inserts multi-line
  text into the editable buffer and Enter submits the complete buffer. Tab completion queries the
  live VM arenas without invoking descriptors (`src/domain/repl_complete.blood`): bare names from
  environment 0/builtins and dotted attributes on modules, classes, instances and builtin types;
  a unique completion or common prefix is inserted, otherwise candidates are listed. When stdin
  is piped the loop deliberately uses canonical OS line editing with the same I/O pump instead
  of raw ANSI rendering (no history/tab/paste editing), preserving byte-for-byte pipe transcripts.
  When stdin is a TTY but stderr is redirected, the raw editor renders through `/dev/tty` if a
  controlling terminal is available, otherwise through stdout when stdout is a TTY, and falls
  back to canonical editing only when no terminal output sink exists; redirected logs never
  receive ANSI control sequences.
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
  modules intact. Syntax diagnostics include the source line and a caret at the token column.
  Runtime tracebacks keep the Python call stack (module, functions, lambdas, generators, dynamic
  `<string>` frames and imported module filenames) and print every frame in CPython order;
  `KeyboardInterrupt` uses the same path.
- **Stdio and streaming**: the REPL installs a scoped `PoolTasks` I/O pump (one shared request
  channel, per-client reply channels) for the session; the same pump now also runs CLI script,
  `-c`, batch-stdin and the initial `-i script`/`-i -c` block, so output streams as it is produced
  and `input()`/`sys.stdin` work outside interactive REPL entries too. `print`,
  `sys.stdout.write`/`writelines`, `sys.stderr.write`, expression display and `help()` stream to
  the terminal as they execute, preserving interleaving instead of waiting for the entry to
  finish. `input(prompt)` writes its prompt, waits for the write acknowledgement, then reads a
  line; `sys.stdin.readline()`, `readline(size)`/`read()` and `readlines()` consume the same stdin
  buffer as the REPL line reader, so lines past the code line are visible to Python and vice
  versa. `input()` raises `EOFError` at end of input. For embedded hosts, `run_source_with_input`,
  `run_string_with_input` and `run_embedded_with_input` preload a text stdin buffer for capture
  runs; otherwise embedded capture runs automatically read ambient host stdin from `Stdio` (for
  non-TTY streams and for TTY-reporting capture layers when the program uses stdin APIs).
- **Ctrl-C during evaluation**: `SIGINT` is watched on the main thread via
  `pythonplon.ports.Interrupts` (`Interrupts.Watch` layer) for both interactive sessions and
  script/batch runs, and polled at VM checkpoints every 256 steps/expressions and inside long
  builtins; it raises `KeyboardInterrupt` as an ordinary `PyErr`
  (catchable by user `try`/`except`, formatted as a traceback when uncaught), and the next prompt
  is ready for input. Ctrl-C at the raw prompt cancels the current line without involving the
  signal watcher. Interruptible builtins include `time.sleep`, iteration/collection builtins
  (`list`/`tuple`/`set`/`sorted`/`reversed` construction, large `int` and mixed/key sorts),
  interruptible network `connect`/`accept`/`recv`, nonblocking file opens/reads and FIFO writes,
  and stdin `input()`/`readline()`/`read()`/`readlines()` waits: the pump polls fd 0 with a short
  timeout and a cancellation flag, so a pending signal cancels the read and leaves the pump ready
  for the next prompt. The socket shim resolves literal/local hosts without a blocking DNS
  lookup.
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
  sessions (and globally as builtins). `help(obj)` formats functions (signature, docstring, file
  and line), classes (MRO bases, methods/attributes, doc), instances (class help plus instance
  attributes), modules (NAME/FILE/DESCRIPTION/NAMES) and built-ins (`Help on built-in function ...
  in module builtins`, CPython-style signatures); full CPython `credits`/`license` texts are
  embedded in `src/domain/site_text.blood`. `sys.displayhook` overrides (callable assignments) are
  invoked for every top-level expression result, including `None`; the default displayhook keeps
  the `None` suppression and `_` binding.
- Interactive metadata: `__name__ == "__main__"`, `sys.argv == [""]` for a bare REPL;
  `__file__` is omitted for `<stdin>`/`<string>`; with `-i script.py` it exists during the script
  and is removed before the interactive loop (matching CPython 3.9.6); `sys.path[0]` is `''` for a
  bare REPL and imports from the current directory resolve through it; script mode uses the
  script directory.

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

Dynamic `eval`/`exec` (`domain/runtime_eval.blood`) builds on the same alignment helpers and keeps
an incremental root `Program` snapshot (`vm.root_prog`): a function defined by dynamic code can
call main-program functions defined in later REPL entries. Live module globals are shared for
top-level `exec` (and a child function environment for `eval`), while explicit `globals`/`locals`
dictionaries keep copy-in/copy-out semantics; dynamic generators resume against their own
program snapshot (`GenObj.dyn_prog`, `genexp_codes` keyed by dynamic program id).

Per-statement filenames (`Program.files`/`stmt_files`) and a call-frame stack on `Vm`
(`vm.frames`, `vm.trace_files`) make tracebacks accurate across REPL entries, imported module
files, lambdas, generators (bytecode line tables) and dynamic `<string>` code. The REPL adapter
installs the streaming `Vm.io` client and runs the pump in a scoped `PoolTasks` fork; linear
`Sink`/`Channel` references are released through `IoClient`/`IoRequest` drop helpers, while
embedded runs keep the in-memory `VmIo.Capture` buffers.

The interactive signal watcher (`src/adapters/repl_signals.blood`) is opened on the REPL thread
for each session and supplied as `pythonplon.ports.Interrupts.Watch`; CLI script/batch runs open
the same watcher around execution, while embedded/worker paths use the host-provided `Interrupts`
layer (default `Off`; worker threads are also skipped by the main-thread interrupt check).
Stale signals are cleared when an entry is accepted and at session start, and interrupt polling
runs while an execution is armed (`vm.interrupts_armed`). `vm_poll_builtin` checks the
deadline and consumes interrupts for long builtins (`vm_builtin_tick`/`vm.poll_ticks` throttle
sort comparators and collection loops); `io_request_vm` waits on its reply channel in short
slices, takes the interrupt, sets the shared `IoClient.cancel` flag and raises after the pump
returns `IoStatus.Cancelled`. The pump (`PumpInput`) polls fd 0 with `std.sys.Poll` when stdin is
interruptible (TTY/pipe/regular file), falling back to blocking reads for capture streams. All
run paths (interactive REPL, initial `-i` block, CLI script/batch, and embedded capture/stream
runs) arm the VM for interrupt polling; CLI runs wrap execution in `Interrupts.Watch`.
Embedded capture runs preload `Vm.capture_stdin` automatically from ambient host `Stdio` streams
(Capture/pipe/redirect) or through the `run_*_with_input` APIs.

## Testing and visual evidence

```sh
python3 tests/tools/repl_conformance.py --bin ./pythonplon   # 50 pipe/scripted scenarios
python3 tests/tools/repl_pty.py --bin ./pythonplon \
    --visual-out docs/repl                                   # real PTY + stream split checks
```

`repl_pty.py` checks seven real-terminal/tool cases: a full-PTY visual session, a split-stream TTY
session (stdout/stderr captured separately), Ctrl-D EOF exit, a redirected-stderr raw-editor
session rendering through `/dev/tty`, a stdout-fallback raw-editor session, a script-mode SIGINT
check, and an editor session exercising
cursor/history/UTF-8 deletion, Ctrl-U kill, tab completion, bracketed multi-line paste, Ctrl-C at
the prompt, SIGINT during evaluation (loops, `time.sleep`, a large sort/list, and a blocked
`input()`), terminal-mode restoration assertions, interactive `input()`, and streaming output
timing. It waits for each prompt and records the raw bytes,
screen-emulated transcript and syntax-coloured HTML in `docs/repl/repl-session.{raw,txt,html}`;
`--png` renders the HTML to `docs/repl/repl-session.png` with headless Chrome/Chromium and fails
loudly if no browser is available. The raw PTY bytes contain ANSI cursor-control sequences from
the raw editor; the transcript is produced by a small VT100 screen emulator and the screenshot is
a rendering of that final screen. The session exercises persistence, multiline `def`, expression
display, `_`, custom `sys.ps1`, traceback recovery and `SystemExit`.

## Status

All previously documented interactive-REPL limitations are implemented: raw line editing (with
`/dev/tty` or stdout-TTY rendering when stderr is redirected), shared stdin/input across
REPL/script/batch/initial blocks, automatic embedded host-stdin capture plus explicit
`run_*_with_input` overrides, streaming output, interruptible long builtins and
stdin/network/FIFO I/O in interactive, script/batch, and embedded runs, multi-frame tracebacks
with carets, and dynamic `exec()`/`eval()` root snapshots. Interrupt polling runs at evaluator checkpoints and
inside sliced builtins as described in the Ctrl-C section above.
