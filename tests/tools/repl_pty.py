#!/usr/bin/env python3
"""Real PTY checks and visual transcript capture for the pythonplon REPL."""
import argparse
import errno
import fcntl
import html
import os
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import termios
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)")


def set_winsize(fd, rows=30, cols=100):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


def drain(fd, timeout=0.05):
    out = b""
    end = time.time() + timeout
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.02)
        if not r:
            break
        try:
            data = os.read(fd, 65536)
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EIO):
                break
            raise
        if not data:
            break
        out += data
    return out


def full_pty_session(bin_path, steps, timeout=10.0, env=None):
    master, slave = pty.openpty()
    set_winsize(slave)
    proc = subprocess.Popen(
        [bin_path],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        start_new_session=True,
        env=env,
    )
    os.close(slave)
    os.set_blocking(master, False)
    buf = b""
    cursor = 0

    def wait_for(pattern, limit=timeout):
        nonlocal buf, cursor
        end = time.time() + limit
        while time.time() < end:
            idx = buf.find(pattern, cursor)
            if idx >= 0:
                cursor = idx + len(pattern)
                return True
            r, _, _ = select.select([master], [], [], 0.05)
            if r:
                try:
                    data = os.read(master, 65536)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        break
                    raise
                if not data:
                    break
                buf += data
            elif proc.poll() is not None:
                break
        return False

    ok = wait_for(b">>> ")
    if not ok:
        proc.kill()
        os.close(master)
        raise AssertionError(f"initial prompt not seen; got {buf!r}")
    for send, expect in steps:
        os.write(master, send)
        if expect is None:
            end = time.time() + timeout
            while time.time() < end and proc.poll() is None:
                buf += drain(master, 0.05)
            break
        if not wait_for(expect):
            proc.kill()
            os.close(master)
            raise AssertionError(f"expected {expect!r} after {send!r}; got {buf[-500:]!r}")
    try:
        rc = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    buf += drain(master, 0.1)
    os.close(master)
    return rc, buf


def stream_tty_session(bin_path, timeout=10.0):
    master, slave = pty.openpty()
    set_winsize(slave)
    env = dict(os.environ, TERM="xterm-256color", LC_ALL="en_US.UTF-8")
    proc = subprocess.Popen(
        [bin_path],
        stdin=slave,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        close_fds=True,
        start_new_session=True,
        env=env,
    )
    os.close(slave)
    os.set_blocking(master, False)
    os.set_blocking(proc.stdout.fileno(), False)
    os.set_blocking(proc.stderr.fileno(), False)
    err_buf = b""
    out_buf = b""

    def pump(limit):
        nonlocal err_buf, out_buf
        end = time.time() + limit
        while time.time() < end:
            fds = [proc.stdout.fileno(), proc.stderr.fileno(), master]
            r, _, _ = select.select(fds, [], [], 0.05)
            if not r:
                if proc.poll() is not None:
                    break
                continue
            for fd in r:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    data = b""
                if fd == proc.stdout.fileno():
                    out_buf += data
                elif fd == proc.stderr.fileno():
                    err_buf += data
                else:
                    pass

    deadline = time.time() + timeout
    while b">>> " not in err_buf and time.time() < deadline:
        pump(0.1)
    assert b">>> " in err_buf, f"no prompt in stderr: {err_buf!r}"
    os.write(master, b"1 + 2\n")
    deadline = time.time() + timeout
    while b"3\n" not in out_buf and time.time() < deadline:
        pump(0.1)
    assert out_buf == b"3\n", f"unexpected stdout: {out_buf!r}"
    os.write(master, b"import sys; sys.exit(0)\n")
    pump(0.2)
    rc = proc.wait(timeout=timeout)
    os.close(master)
    assert rc == 0, f"exit {rc}"
    assert b"Python 3.9.6 (pythonplon)" in err_buf
    assert b">>> " in err_buf
    assert b"3\n" not in err_buf
    return rc, out_buf, err_buf


def normalize(raw, cols=100, rows=30):
    """Apply the raw byte stream to a small VT100 screen and return its text."""
    text = raw.decode("utf-8", "replace")
    grid = [[" "] * cols for _ in range(rows)]
    r = 0
    c = 0
    i = 0
    n = len(text)

    def ensure(row):
        nonlocal grid
        while row >= len(grid):
            grid.append([" "] * cols)

    while i < n:
        ch = text[i]
        if ch == "\x1b":
            if i + 1 < n and text[i + 1] == "[":
                j = i + 2
                while j < n and not ("@" <= text[j] <= "~"):
                    j += 1
                if j >= n:
                    break
                params = text[i + 2 : j]
                final = text[j]
                nums = []
                for part in params.lstrip("?").split(";"):
                    if part.isdigit():
                        nums.append(int(part))
                    else:
                        nums.append(0)
                a = nums[0] if nums and nums[0] > 0 else 1
                if final == "A":
                    r = max(0, r - a)
                elif final == "B":
                    r = min(rows - 1, r + a)
                elif final == "C":
                    c = min(cols - 1, c + a)
                elif final == "D":
                    c = max(0, c - a)
                elif final == "G":
                    c = min(cols - 1, max(0, a - 1))
                elif final == "H":
                    rr = nums[0] if len(nums) > 0 and nums[0] > 0 else 1
                    cc = nums[1] if len(nums) > 1 and nums[1] > 0 else 1
                    r = min(rows - 1, rr - 1)
                    c = min(cols - 1, cc - 1)
                elif final == "J":
                    mode = nums[0] if nums else 0
                    if mode == 2:
                        grid = [[" "] * cols for _ in range(rows)]
                        r = 0
                        c = 0
                    else:
                        ensure(r)
                        for cc in range(c, cols):
                            grid[r][cc] = " "
                        for rr in range(r + 1, len(grid)):
                            grid[rr] = [" "] * cols
                elif final == "K":
                    mode = nums[0] if nums else 0
                    ensure(r)
                    if mode == 2:
                        grid[r] = [" "] * cols
                    else:
                        for cc in range(c, cols):
                            grid[r][cc] = " "
                i = j + 1
                continue
            i += 1
            continue
        if ch == "\r":
            c = 0
        elif ch == "\n":
            r = min(len(grid) - 1 if len(grid) >= rows else r + 1, r + 1)
            ensure(r)
            c = 0
        elif ch == "\x08":
            c = max(0, c - 1)
        elif ch == "\t":
            c = min(cols - 1, (c // 8 + 1) * 8)
        elif ch >= " ":
            ensure(r)
            grid[r][c] = ch
            if c + 1 >= cols:
                c = 0
                r += 1
                ensure(r)
            else:
                c += 1
        i += 1
    lines = ["".join(row).rstrip() for row in grid]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + ("\n" if lines else "")


def render_html(raw, title="pythonplon REPL", meta=""):
    text = normalize(raw)
    rows = []
    for line in text.split("\n"):
        esc = html.escape(line)
        if line.startswith(">>> ") or line.startswith("py> ") or line.startswith("... "):
            idx = line.find(" ")
            prompt = html.escape(line[: idx + 1])
            rest = html.escape(line[idx + 1 :])
            rows.append(f'<div class="line"><span class="prompt">{prompt}</span><span class="input">{rest}</span></div>')
        elif "Traceback" in line or "Error:" in line or ("Error" in line and line[:1].isupper()):
            rows.append(f'<div class="line err">{esc}</div>')
        elif line == "":
            rows.append('<div class="line">&nbsp;</div>')
        else:
            rows.append(f'<div class="line out">{esc}</div>')
    body = "\n".join(rows)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #010409; padding: 24px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
.terminal {{ background: #0d1117; border: 1px solid #30363d; border-radius: 12px; overflow: hidden; box-shadow: 0 18px 50px rgba(0,0,0,.45); margin: 0 auto; max-width: 1000px; }}
.bar {{ background: #161b22; border-bottom: 1px solid #30363d; padding: 10px 14px; display: flex; align-items: center; gap: 8px; color: #8b949e; font-size: 12px; }}
.dot {{ width: 12px; height: 12px; border-radius: 50%; display: inline-block; }}
.red {{ background:#ff5f56; }} .yellow {{ background:#ffbd2e; }} .green {{ background:#27c93f; }}
.bar .title {{ margin-left: 8px; }}
pre {{ margin: 0; padding: 18px 20px 22px; color: #e6edf3; font-family: inherit; font-size: 14px; line-height: 1.55; white-space: pre-wrap; }}
.line {{ min-height: 1.55em; }}
.prompt {{ color: #7ee787; font-weight: 600; }}
.input {{ color: #e6edf3; }}
.out {{ color: #79c0ff; }}
.err {{ color: #ff7b72; }}
</style></head>
<body><div class="terminal">
  <div class="bar"><span class="dot red"></span><span class="dot yellow"></span><span class="dot green"></span><span class="title">pythonplon — interactive REPL</span></div>
  <pre>{body}</pre>
</div></body></html>"""

EXPECTED_VISUAL_TRANSCRIPT = """Python 3.9.6 (pythonplon)
Type "help", "copyright", "credits" or "license" for more information.
>>> 1 + 2
3
>>> x = 10
>>> x * 3
30
>>> def square(n):
...     return n * n
...
>>> square(12)
144
>>> _ + 1
145
>>> import sys; sys.ps1 = 'py> '
py> 1 / 0
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
ZeroDivisionError: division by zero
py> print('still alive', 6 * 7)
still alive 42
py> exit()
"""

VISUAL_STEPS = [
    (b"1 + 2\n", b"\x1b[?2004h>>> "),
    (b"x = 10\n", b"\x1b[?2004h>>> "),
    (b"x * 3\n", b"\x1b[?2004h>>> "),
    (b"def square(n):\n", b"\x1b[?2004h... "),
    (b"    return n * n\n", b"\x1b[?2004h... "),
    (b"\n", b"\x1b[?2004h>>> "),
    (b"square(12)\n", b"\x1b[?2004h>>> "),
    (b'_ + 1\n', b"\x1b[?2004h>>> "),
    (b"import sys; sys.ps1 = 'py> '\n", b"\x1b[?2004hpy> "),
    (b"1 / 0\n", b"\x1b[?2004hpy> "),
    (b"print('still alive', 6 * 7)\n", b"\x1b[?2004hpy> "),
    (b"exit()\n", None),
]


def editor_pty_checks(bin_path, timeout=10.0):
    """Drive real raw-mode editing, completion, paste, input and Ctrl-C."""
    master, slave = pty.openpty()
    set_winsize(slave, rows=30, cols=100)
    env = dict(os.environ, TERM="xterm-256color", LC_ALL="en_US.UTF-8", PYTHONSTARTUP="")
    proc = subprocess.Popen(
        [bin_path, "-q"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        start_new_session=True,
        env=env,
    )
    os.set_blocking(master, False)
    buf = b""
    cursor = 0

    def wait_for(pattern, limit=timeout):
        nonlocal buf, cursor
        end = time.time() + limit
        while time.time() < end:
            idx = buf.find(pattern, cursor)
            if idx >= 0:
                cursor = idx + len(pattern)
                return True
            r, _, _ = select.select([master], [], [], 0.05)
            if r:
                try:
                    data = os.read(master, 65536)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        break
                    raise
                if not data:
                    break
                buf += data
            elif proc.poll() is not None:
                break
        return False

    def send(data):
        os.write(master, data)

    def expect_prompt(limit=timeout):
        return wait_for(b"\x1b[?2004h>>> ", limit)

    def expect_cont(limit=timeout):
        return wait_for(b"\x1b[?2004h... ", limit)

    def lflag():
        return termios.tcgetattr(slave)[3]

    try:
        assert expect_prompt(), f"initial raw prompt missing: {buf[-300:]!r}"
        assert not (lflag() & termios.ICANON), "prompt should be in raw mode"
        assert not (lflag() & termios.ECHO), "raw prompt should not echo"
        assert not (lflag() & termios.ISIG), "raw prompt should not raise SIGINT"

        # Editing: Ctrl-A insert, backspace, UTF-8 grapheme Delete, kill line.
        send(b"1 + 2\x01")
        send(b"0 + ")
        send(b"\r")
        assert expect_prompt()
        assert b"3\r\n" in buf

        send(b"'\xc3\xa9x'\x1b[D\x1b[D\x1b[3~\r")
        assert expect_prompt()
        assert "'é'".encode("utf-8") in buf

        send(b"garbage\x15print('ok')\r")
        assert expect_prompt()
        assert b"ok\r\n" in buf

        # History: up recalls the previous entry and executes it again.
        send(b"x = 10\r")
        assert expect_prompt()
        send(b"x = 20\r")
        assert expect_prompt()
        send(b"\x1b[A")
        send(b"\x15")
        send(b"x * 2\r")
        assert expect_prompt()
        before_history = len(buf)
        send(b"\x1b[A\r")
        assert expect_prompt()
        assert b"40\r\n" in buf[before_history:], "history recall did not execute x * 2"

        # Tab completion: unique prefix and attribute completion.
        send(b"alpha = 123\r")
        assert expect_prompt()
        send(b"alph\t\r")
        assert expect_prompt()
        assert b"123\r\n" in buf
        send(b"import sys\r")
        assert expect_prompt()
        mark = len(buf)
        send(b"sys.pa\t")
        # Tab completes to the unique sys.path attribute.
        send(b"\r")
        assert expect_prompt()
        assert b"sys.path" in buf[mark:]
        assert b"['" in buf[mark:]

        # Bracketed paste inserts multiple lines without submitting early.
        send(b"\x1b[200~print('p1')\nprint('p2')\x1b[201~")
        assert expect_prompt(0.2) is False
        send(b"\r")
        assert expect_prompt()
        assert b"p1\r\n" in buf and b"p2\r\n" in buf

        # Ctrl-C at the raw prompt cancels the line and reprompts.
        send(b"incomplete\x03")
        assert expect_prompt()
        mark = len(buf)
        send(b"2 + 2\r")
        assert expect_prompt()
        assert b"4\r\n" in buf[mark:]
        assert b"NameError" not in buf[mark:]

        # Ctrl-C during evaluation: terminal is cooked while Python runs.
        send(b"exec('while True: pass')\r")
        assert wait_for(b"\x1b[?2004l", 5.0), "evaluation never left raw mode"
        cooked_deadline = time.time() + 2.0
        while time.time() < cooked_deadline and not (lflag() & termios.ICANON):
            time.sleep(0.01)
        assert (lflag() & termios.ICANON), "terminal not restored during evaluation"
        assert (lflag() & termios.ECHO), "echo not restored during evaluation"
        assert (lflag() & termios.ISIG), "ISIG not restored during evaluation"
        os.kill(proc.pid, signal.SIGINT)
        assert expect_prompt(5.0), f"no prompt after SIGINT: {buf[-400:]!r}"
        assert b"KeyboardInterrupt" in buf
        mark = len(buf)
        send(b"2 + 2\r")
        assert expect_prompt()
        assert b"4\r\n" in buf[mark:]

        # Interactive input(): prompt appears, canonical editing reads a line.
        mark = len(buf)
        send(b"name = input('Name? ')\r")
        assert wait_for(b"\x1b[?2004l", 5.0), "did not leave raw mode for input"
        assert wait_for(b"Name? ", 5.0), "input prompt missing"
        in_deadline = time.time() + 2.0
        while time.time() < in_deadline and not (lflag() & termios.ICANON):
            time.sleep(0.01)
        assert (lflag() & termios.ICANON), "input should run in canonical mode"
        send(b"Ada\r")
        assert expect_prompt()
        send(b"name\r")
        assert expect_prompt()
        assert b"'Ada'\r\n" in buf[mark:]

        # Streaming output: first print arrives before the entry completes.
        send(b"import time\r")
        assert expect_prompt()
        mark = len(buf)
        send(b'exec("import time\\nfor i in range(2):\\n    print(i, flush=True)\\n    time.sleep(0.6)")\r')
        deadline = time.time() + 4.0
        while b"0\r\n" not in buf[mark:] and time.time() < deadline:
            wait_for(b"0\r\n", 0.2)
        assert b"0\r\n" in buf[mark:], "first streamed line missing"
        assert b"1\r\n" not in buf[mark:], "output was buffered until entry completion"
        assert expect_prompt(4.0)
        assert b"1\r\n" in buf[mark:]

        # Interrupts during blocking builtins: sleep, large sort/list, input().
        mark = len(buf)
        send(b"import time\r")
        assert expect_prompt()
        send(b"time.sleep(10)\r")
        assert wait_for(b"\x1b[?2004l", 5.0)
        poll_deadline = time.time() + 2.0
        while time.time() < poll_deadline and not (lflag() & termios.ICANON):
            time.sleep(0.01)
        os.kill(proc.pid, signal.SIGINT)
        assert expect_prompt(5.0), f"no prompt after sleep interrupt: {buf[mark:][-300:]!r}"
        assert b"KeyboardInterrupt" in buf[mark:]
        mark = len(buf)
        send(b"sorted(list(range(5000000)), reverse=True)\r")
        assert wait_for(b"\x1b[?2004l", 5.0)
        time.sleep(0.05)
        os.kill(proc.pid, signal.SIGINT)
        assert expect_prompt(6.0), f"no prompt after sort interrupt: {buf[mark:][-300:]!r}"
        assert b"KeyboardInterrupt" in buf[mark:]
        mark = len(buf)
        send(b"2 + 2\r")
        assert expect_prompt()
        assert b"4\r\n" in buf[mark:]

        mark = len(buf)
        send(b"input('Wait? ')\r")
        assert wait_for(b"\x1b[?2004l", 5.0)
        assert wait_for(b"Wait? ", 5.0)
        in_wait_deadline = time.time() + 2.0
        while time.time() < in_wait_deadline and not (lflag() & termios.ICANON):
            time.sleep(0.01)
        os.kill(proc.pid, signal.SIGINT)
        assert expect_prompt(5.0), f"no prompt after input interrupt: {buf[mark:][-300:]!r}"
        assert b"KeyboardInterrupt" in buf[mark:]
        mark = len(buf)
        send(b"2 + 2\r")
        assert expect_prompt()
        assert b"4\r\n" in buf[mark:]

        # Exit cleanly and ensure cooked mode is restored after raw editing.
        # Keep draining the PTY while the child restores termios: tcsetattr
        # with TCSAFLUSH waits for pending output to drain.
        time.sleep(0.1)
        mark = len(buf)
        send(b"\x04")
        end = time.time() + timeout
        while time.time() < end and proc.poll() is None:
            r, _, _ = select.select([master], [], [], 0.02)
            if r:
                try:
                    data = os.read(master, 65536)
                    if data:
                        buf += data
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
            time.sleep(0.01)
        assert proc.poll() is not None, "editor REPL did not exit on Ctrl-D"
        rc = proc.wait(timeout=1.0)
        assert rc == 0, f"editor PTY exit {rc}"
        assert b"Traceback" not in buf[mark:]
        restored = termios.tcgetattr(slave)[3]
        assert (restored & termios.ICANON) and (restored & termios.ECHO), "terminal not restored after exit"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        try:
            os.close(slave)
        except OSError:
            pass
        os.close(master)


def redirected_stderr_editor_check(bin_path, timeout=10.0):
    """Raw editing with stdin on a TTY and stderr redirected to a pipe."""
    master, slave = pty.openpty()
    set_winsize(slave, rows=30, cols=100)
    env = dict(os.environ, TERM="xterm-256color", LC_ALL="en_US.UTF-8", PYTHONSTARTUP="")

    def setup():
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

    proc = subprocess.Popen(
        [bin_path, "-q"],
        stdin=slave,
        stdout=slave,
        stderr=subprocess.PIPE,
        close_fds=True,
        preexec_fn=setup,
        env=env,
    )
    os.close(slave)
    os.set_blocking(master, False)
    os.set_blocking(proc.stderr.fileno(), False)
    tty_buf = b""
    err_buf = b""

    def pump(limit=0.2):
        nonlocal tty_buf, err_buf
        end = time.time() + limit
        while time.time() < end:
            fds = [master, proc.stderr.fileno()]
            r, _, _ = select.select(fds, [], [], 0.02)
            if not r:
                continue
            for fd in r:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    data = b""
                if fd == master:
                    tty_buf += data
                else:
                    err_buf += data

    try:
        deadline = time.time() + timeout
        while b"\x1b[?2004h>>> " not in tty_buf and time.time() < deadline:
            pump(0.1)
        assert b"\x1b[?2004h>>> " in tty_buf, f"raw prompt missing on /dev/tty: {tty_buf!r}"
        os.write(master, b"2+3\r")
        deadline = time.time() + timeout
        while b"5\r\n" not in tty_buf and time.time() < deadline:
            pump(0.1)
        assert b"5\r\n" in tty_buf, f"result missing on tty: {tty_buf[-300:]!r}"
        deadline = time.time() + timeout
        while tty_buf.count(b"\x1b[?2004h>>> ") < 3 and time.time() < deadline:
            pump(0.1)
        assert b"\x1b[?2004h>>> " in tty_buf[-200:], f"next raw prompt missing: {tty_buf[-200:]!r}"
        os.write(master, b"\x04")
        end = time.time() + timeout
        while time.time() < end and proc.poll() is None:
            pump(0.05)
        assert proc.poll() is not None, "redirected-stderr editor did not exit"
        rc = proc.wait(timeout=1.0)
        assert rc == 0, f"redirected-stderr exit {rc}"
        assert b">>>" not in err_buf and b"\x1b" not in err_buf, f"ANSI leaked to stderr pipe: {err_buf!r}"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)


def stdout_fallback_editor_check(bin_path, timeout=10.0):
    """Raw editing with stderr redirected and no ctty falls back to stdout TTY."""
    master, slave = pty.openpty()
    set_winsize(slave, rows=30, cols=100)
    env = dict(os.environ, TERM="xterm-256color", LC_ALL="en_US.UTF-8", PYTHONSTARTUP="")
    proc = subprocess.Popen(
        [bin_path, "-q"],
        stdin=slave,
        stdout=slave,
        stderr=subprocess.PIPE,
        close_fds=True,
        start_new_session=True,
        env=env,
    )
    os.close(slave)
    os.set_blocking(master, False)
    os.set_blocking(proc.stderr.fileno(), False)
    tty_buf = b""
    err_buf = b""

    def pump(limit=0.2):
        nonlocal tty_buf, err_buf
        end = time.time() + limit
        while time.time() < end:
            r, _, _ = select.select([master, proc.stderr.fileno()], [], [], 0.02)
            for fd in r:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    data = b""
                if fd == master:
                    tty_buf += data
                else:
                    err_buf += data

    try:
        deadline = time.time() + timeout
        while b"\x1b[?2004h>>> " not in tty_buf and time.time() < deadline:
            pump(0.1)
        assert b"\x1b[?2004h>>> " in tty_buf, f"stdout raw prompt missing: {tty_buf!r}"
        os.write(master, b"2+3\r")
        deadline = time.time() + timeout
        while b"5\r\n" not in tty_buf and time.time() < deadline:
            pump(0.1)
        assert b"5\r\n" in tty_buf, f"stdout fallback result missing: {tty_buf[-200:]!r}"
        deadline = time.time() + timeout
        while tty_buf.count(b"\x1b[?2004h>>> ") < 3 and time.time() < deadline:
            pump(0.1)
        assert b"\x1b[?2004h>>> " in tty_buf[-200:], f"next stdout prompt missing: {tty_buf[-200:]!r}"
        os.write(master, b"\x04")
        end = time.time() + timeout
        while time.time() < end and proc.poll() is None:
            pump(0.05)
        assert proc.poll() is not None, "stdout fallback editor did not exit"
        rc = proc.wait(timeout=1.0)
        assert rc == 0, f"stdout fallback exit {rc}"
        assert b">>>" not in err_buf and b"\x1b" not in err_buf, f"ANSI leaked to stderr pipe: {err_buf!r}"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)


def script_interrupt_check(bin_path, timeout=10.0):
    """SIGINT interrupts long builtins and blocked stdin in script runs."""
    cases = [
        ("import time\ntime.sleep(10)", None),
        ("input()", subprocess.PIPE),
    ]
    for code, stdin_mode in cases:
        proc = subprocess.Popen(
            [bin_path, "-c", code],
            stdin=stdin_mode,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        time.sleep(0.25)
        proc.send_signal(signal.SIGINT)
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise AssertionError(f"script did not respond to SIGINT: {code!r}")
        assert proc.returncode != 0, f"script SIGINT exit {proc.returncode}"
        assert "KeyboardInterrupt" in err, f"missing KeyboardInterrupt for {code!r}: {err!r}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(ROOT, "pythonplon"))
    ap.add_argument("--visual-out", default="")
    ap.add_argument("--png", default="")
    ap.add_argument("--timeout", type=float, default=10.0)
    args = ap.parse_args()
    env = dict(os.environ, TERM="xterm-256color", LC_ALL="en_US.UTF-8", PYTHONSTARTUP="")
    rc, raw = full_pty_session(args.bin, VISUAL_STEPS, args.timeout, env=env)
    text = normalize(raw)
    assert rc == 0, f"full PTY exit {rc}"
    assert text == EXPECTED_VISUAL_TRANSCRIPT, f"PTY transcript mismatch:\n{text!r}"
    stream_tty_session(args.bin, args.timeout)
    rc_eof, raw_eof = full_pty_session(args.bin, [(b"\x04", None)], args.timeout, env=env)
    assert rc_eof == 0, f"EOF PTY exit {rc_eof}"
    assert b">>> " in raw_eof and b"Traceback" not in raw_eof
    editor_pty_checks(args.bin, args.timeout)
    redirected_stderr_editor_check(args.bin, args.timeout)
    stdout_fallback_editor_check(args.bin, args.timeout)
    script_interrupt_check(args.bin, args.timeout)
    print("PASS full_pty_visual session")
    print("PASS stream_tty_prompt_split")
    print("PASS eof_pty_exit")
    print("PASS editor_completion_paste_interrupt_input_streaming")
    print("PASS redirected_stderr_raw_editor")
    print("PASS stdout_fallback_raw_editor")
    print("PASS script_mode_sigint")
    if args.visual_out:
        out_dir = args.visual_out
        os.makedirs(out_dir, exist_ok=True)
        raw_path = os.path.join(out_dir, "repl-session.raw")
        txt_path = os.path.join(out_dir, "repl-session.txt")
        html_path = os.path.join(out_dir, "repl-session.html")
        with open(raw_path, "wb") as f:
            f.write(raw)
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(text)
        meta = "Persistent Program + VM session · multiline compound input · expression display + `_` · custom sys.ps1 prompt · traceback recovery · SystemExit"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(render_html(raw, "pythonplon interactive REPL", meta))
        print(f"WROTE {raw_path}")
        print(f"WROTE {txt_path}")
        print(f"WROTE {html_path}")
        if args.png:
            chrome_candidates = [
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
            ]
            chrome = next((c for c in chrome_candidates if os.path.exists(c)), None)
            if chrome is None:
                raise RuntimeError("--png requires headless Google Chrome or Chromium")
            else:
                os.makedirs(os.path.dirname(os.path.abspath(args.png)), exist_ok=True)
                subprocess.run(
                    [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                     "--window-size=1100,1100", f"--screenshot={args.png}", "file://" + os.path.abspath(html_path)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                print(f"WROTE {args.png}")
    print("SUMMARY passed=7 failed=0")


if __name__ == "__main__":
    main()
