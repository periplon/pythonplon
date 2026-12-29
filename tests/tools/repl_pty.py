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


def normalize(raw):
    text = raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    text = ANSI_RE.sub("", text)
    text = text.replace("\x08", "")
    return text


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
    (b"1 + 2\n", b">>> "),
    (b"x = 10\n", b">>> "),
    (b"x * 3\n", b">>> "),
    (b"def square(n):\n", b"... "),
    (b"    return n * n\n", b"... "),
    (b"\n", b">>> "),
    (b"square(12)\n", b">>> "),
    (b'_ + 1\n', b">>> "),
    (b"import sys; sys.ps1 = 'py> '\n", b"\r\npy> "),
    (b"1 / 0\n", b"py> "),
    (b"print('still alive', 6 * 7)\n", b"py> "),
    (b"exit()\n", None),
]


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
    print("PASS full_pty_visual session")
    print("PASS stream_tty_prompt_split")
    print("PASS eof_pty_exit")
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
    print("SUMMARY passed=3 failed=0")


if __name__ == "__main__":
    main()
