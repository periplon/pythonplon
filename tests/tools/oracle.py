#!/usr/bin/env python3
"""Differential conformance oracle runner for pythonplon.

Discovers tests/conformance/*.py, runs each program with the CPython oracle
(`python3`) and/or with a pythonplon binary, and compares stdout/exit status
against the committed expected transcripts in tests/conformance/expected/.

Usage:
    python3 tests/tools/oracle.py --write-expected
    python3 tests/tools/oracle.py
    python3 tests/tools/oracle.py --bin ./pythonplon
    python3 tests/tools/oracle.py --bin ./pythonplon --tier t1 --filter strings
    python3 tests/tools/oracle.py --bin ./pythonplon --json

Stdlib only. Exit status: 0 = all passed, 1 = at least one failure,
2 = configuration/setup error.
"""

import argparse
import difflib
import itertools
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFORMANCE_DIR = ROOT / "tests" / "conformance"
EXPECTED_DIR = CONFORMANCE_DIR / "expected"

SUMMARY_RE = re.compile(r"^SUMMARY passed=(\d+) failed=(\d+)\s*$", re.MULTILINE)
PASS_LINE_RE = re.compile(r"^PASS ", re.MULTILINE)
FAIL_LINE_RE = re.compile(r"^FAIL ", re.MULTILINE)
DIFF_MAX_LINES = 40

ARGS_PRESETS = {
    # Default invocation: BIN <file>
    "file": ["{bin}", "{file}"],
    "direct": ["{bin}", "{file}"],
    # Alternative invocations selectable via --args-mode.
    "flag": ["{bin}", "--file", "{file}"],
    "run": ["{bin}", "run", "{file}"],
}


def normalize_newlines(data):
    """Normalize line endings only (CRLF and lone CR become LF)."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def decode_for_text(data):
    return normalize_newlines(data).decode("utf-8", errors="replace")


def count_checks(raw):
    """Roughly count checks from the transcript.

    Prefers the `SUMMARY passed=N failed=M` line emitted by corpus files,
    otherwise falls back to counting PASS/FAIL lines.
    """
    text = decode_for_text(raw)
    summaries = SUMMARY_RE.findall(text)
    if summaries:
        return sum(int(p) + int(f) for p, f in summaries)
    return len(PASS_LINE_RE.findall(text)) + len(FAIL_LINE_RE.findall(text))


def discover(tier=None, substr=None):
    if not CONFORMANCE_DIR.is_dir():
        return []
    files = sorted(CONFORMANCE_DIR.glob("*.py"))
    selected = []
    for path in files:
        name = path.name
        if tier and not name.startswith(tier + "_"):
            continue
        if substr and substr not in name:
            continue
        selected.append(path)
    return selected


def tier_of(name):
    if "_" in name:
        prefix = name.split("_", 1)[0]
        if prefix in ("t1", "t2", "t3"):
            return prefix
    return "other"


def build_bin_cmd(binary, args_mode, script_path):
    """Build the argv for running the interpreter binary on a script."""
    mode = args_mode or "file"
    template = ARGS_PRESETS.get(mode)
    if template is None:
        # Arbitrary template: must reference {bin} and/or {file}.
        template = mode.split()
        if not any("{bin}" in tok for tok in template):
            template = ["{bin}"] + template
    cmd = []
    for tok in template:
        tok = tok.replace("{bin}", str(binary)).replace("{file}", str(script_path))
        cmd.append(tok)
    return cmd


def run_process(cmd, timeout, cwd):
    """Run cmd, capturing stdout/stderr bytes. Returns (rc, stdout, stderr, timed_out, error)."""
    start = time.monotonic()
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        return 127, b"", b"", False, "failed to launch %r: %s" % (cmd[0], exc)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out or b"", err or b"", False, None
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            out, err = b"", b""
        elapsed = time.monotonic() - start
        return (
            -1,
            out or b"",
            err or b"",
            True,
            "timed out after %.1fs" % timeout if elapsed >= 0 else "timed out after %.1fs" % timeout,
        )


def expected_paths(script_path):
    stem = script_path.stem
    return EXPECTED_DIR / (stem + ".out"), EXPECTED_DIR / (stem + ".status")


def read_expected(script_path):
    out_path, status_path = expected_paths(script_path)
    if not out_path.is_file():
        return None, None, None
    out_bytes = out_path.read_bytes()
    status = 0
    if status_path.is_file():
        text = status_path.read_text(encoding="utf-8").strip()
        try:
            status = int(text)
        except ValueError:
            status = 1
    return out_bytes, status, out_path


def write_expected(script_path, stdout_bytes, rc):
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)
    out_path, status_path = expected_paths(script_path)
    with open(out_path, "wb") as fh:
        fh.write(stdout_bytes)
    if rc != 0:
        status_path.write_text("%d\n" % rc, encoding="utf-8")
    elif status_path.exists():
        status_path.unlink()
    return out_path


def make_diff(expected_bytes, actual_bytes, script_name):
    exp_lines = decode_for_text(expected_bytes).splitlines(keepends=True)
    act_lines = decode_for_text(actual_bytes).splitlines(keepends=True)
    diff_iter = difflib.unified_diff(
        exp_lines,
        act_lines,
        fromfile="expected/%s.out" % script_name,
        tofile="actual/%s.out" % script_name,
        lineterm="\n",
    )
    lines = list(itertools.islice(diff_iter, DIFF_MAX_LINES))
    truncated = False
    # Detect whether more diff lines existed beyond the limit.
    for _ in itertools.islice(diff_iter, 1):
        truncated = True
        break
    text = "".join(
        line if line.endswith("\n") else line + "\n" for line in lines
    )
    if truncated:
        text += "... (diff truncated after %d lines)\n" % DIFF_MAX_LINES
    return text


def trim(text, limit=4000):
    if len(text) <= limit:
        return text
    return text[:limit] + "\n... (truncated)"


def compare_result(script_path, rc, stdout_bytes, stderr_bytes, timed_out, launch_error,
                   expected_bytes, expected_status, timeout):
    """Return (passed, reason, diff_text)."""
    name = script_path.name
    if launch_error:
        return False, launch_error, ""
    if timed_out:
        return False, "timed out after %ss" % timeout, ""
    if expected_bytes is None:
        return False, "missing expected transcript (run with --write-expected)", ""
    exp_norm = normalize_newlines(expected_bytes)
    act_norm = normalize_newlines(stdout_bytes)
    reasons = []
    if rc != expected_status:
        reasons.append("exit code %s != expected %s" % (rc, expected_status))
    if exp_norm != act_norm:
        reasons.append("stdout differs")
    if reasons:
        diff_text = make_diff(expected_bytes, stdout_bytes, name)
        if rc != expected_status:
            err_text = decode_for_text(stderr_bytes).strip()
            if err_text:
                diff_text += "--- stderr ---\n" + trim(err_text) + "\n"
        return False, "; ".join(reasons), diff_text
    return True, None, ""


def resolve_binary(args):
    """Resolve --bin / PYTHONPLON_BIN / default ./pythonplon. Returns (Path|None, error|None)."""
    raw = args.bin or os.environ.get("PYTHONPLON_BIN")
    explicit = raw is not None
    if raw:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            # Prefer resolving relative to the current directory, then project root.
            cwd_candidate = (Path.cwd() / candidate)
            root_candidate = (ROOT / candidate)
            if cwd_candidate.exists():
                candidate = cwd_candidate
            else:
                candidate = root_candidate
        candidate = candidate.resolve()
        if not candidate.exists():
            return None, "interpreter binary not found: %s" % candidate
        if candidate.is_dir():
            return None, "interpreter binary is a directory: %s" % candidate
        if not os.access(str(candidate), os.X_OK):
            return None, "interpreter binary is not executable: %s" % candidate
        return candidate, None
    default = ROOT / "pythonplon"
    if default.is_file() and os.access(str(default), os.X_OK):
        return default.resolve(), None
    if explicit:
        return None, "interpreter binary not specified"
    return None, None


def oracle_python(args):
    return args.oracle_python or sys.executable or "python3"


def cmd_write_expected(files, args):
    results = []
    failures = 0
    for path in files:
        cmd = [oracle_python(args), str(path)]
        rc, out, err, timed_out, launch_error = run_process(cmd, args.timeout, ROOT)
        if launch_error or timed_out:
            failures += 1
            results.append({
                "name": path.name,
                "tier": tier_of(path.name),
                "status": "error",
                "reason": launch_error or ("timed out after %ss" % args.timeout),
                "exit_code": rc,
                "checks": 0,
                "wrote": False,
            })
            continue
        out_path = write_expected(path, out, rc)
        results.append({
            "name": path.name,
            "tier": tier_of(path.name),
            "status": "written",
            "exit_code": rc,
            "expected_status": rc,
            "checks": count_checks(out),
            "bytes": len(out),
            "wrote": True,
            "expected": str(out_path.relative_to(ROOT)),
            "stderr_nonempty": bool(err.strip()),
        })
    total_checks = sum(r.get("checks", 0) for r in results)
    written = sum(1 for r in results if r.get("wrote"))
    if args.json:
        report = {
            "mode": "write-expected",
            "oracle": oracle_python(args),
            "files": results,
            "summary": {
                "files_total": len(results),
                "files_written": written,
                "files_error": failures,
                "checks": total_checks,
            },
        }
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        for r in results:
            if r["status"] == "written":
                note = ""
                if r["exit_code"] != 0:
                    note = " (exit %d, recorded in .status)" % r["exit_code"]
                if r.get("stderr_nonempty"):
                    note += " [stderr non-empty]"
                print("WROTE %s%s" % (r["expected"], note))
            else:
                print("ERROR %s: %s" % (r["name"], r["reason"]))
        print(
            "Wrote %d/%d expected transcripts (%d checks, oracle=%s)"
            % (written, len(results), total_checks, oracle_python(args))
        )
    return 1 if failures else 0


def cmd_compare(files, args, binary):
    mode = "binary" if binary else "oracle"
    if binary:
        runner_desc = str(binary)
    else:
        runner_desc = oracle_python(args)

    results = []
    failures = 0
    total_checks = 0
    for path in files:
        expected_bytes, expected_status, exp_path = read_expected(path)
        if binary:
            cmd = build_bin_cmd(binary, args.args_mode, path)
        else:
            cmd = [oracle_python(args), str(path)]
        if args.verbose:
            print("RUN %s: %s" % (path.name, " ".join(cmd)), file=sys.stderr)
        started = time.monotonic()
        rc, out, err, timed_out, launch_error = run_process(cmd, args.timeout, ROOT)
        duration_ms = int((time.monotonic() - started) * 1000)

        if expected_bytes is None:
            passed = False
            reason = "missing expected transcript (run with --write-expected)"
            diff_text = ""
        elif launch_error or timed_out:
            passed = False
            reason = launch_error or ("timed out after %ss" % args.timeout)
            diff_text = ""
            if out:
                diff_text = make_diff(expected_bytes, out, path.name)
        else:
            passed, reason, diff_text = compare_result(
                path, rc, out, err, timed_out, launch_error,
                expected_bytes, expected_status if expected_status is not None else 0,
                args.timeout,
            )

        checks = count_checks(expected_bytes if expected_bytes is not None else out)
        total_checks += checks
        if not passed:
            failures += 1
        entry = {
            "name": path.name,
            "tier": tier_of(path.name),
            "status": "pass" if passed else "fail",
            "reason": reason,
            "exit_code": rc,
            "expected_exit_code": expected_status if expected_status is not None else 0,
            "checks": checks,
            "duration_ms": duration_ms,
        }
        if not passed:
            entry["diff"] = diff_text
            if binary and err.strip():
                entry["stderr"] = trim(decode_for_text(err), 2000)
        results.append(entry)

        if not args.json:
            if passed:
                print("PASS %s (%d checks)" % (path.name, checks))
            else:
                print("FAIL %s: %s" % (path.name, reason))
                if diff_text:
                    sys.stdout.write(diff_text)
                    if not diff_text.endswith("\n"):
                        sys.stdout.write("\n")
                if not binary and err.strip():
                    sys.stdout.write("--- stderr ---\n%s\n" % trim(decode_for_text(err)))
                if binary and err.strip() and not diff_text:
                    sys.stdout.write("--- stderr ---\n%s\n" % trim(decode_for_text(err)))

    files_passed = len(results) - failures
    summary = {
        "files_total": len(results),
        "files_passed": files_passed,
        "files_failed": failures,
        "checks": total_checks,
    }
    if args.json:
        report = {
            "mode": mode,
            "runner": runner_desc,
            "args_mode": args.args_mode if binary else None,
            "filter": args.filter,
            "tier": args.tier,
            "files": results,
            "summary": summary,
        }
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        print(
            "SUMMARY mode=%s runner=%s files_passed=%d files_failed=%d files_total=%d checks~%d"
            % (mode, runner_desc, files_passed, failures, len(results), total_checks)
        )
    return 1 if failures else 0


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Differential conformance oracle runner for pythonplon."
    )
    parser.add_argument(
        "--write-expected",
        action="store_true",
        help="Regenerate tests/conformance/expected/*.out using CPython.",
    )
    parser.add_argument(
        "--bin",
        metavar="PATH",
        default=None,
        help="Interpreter binary to test (default: $PYTHONPLON_BIN or ./pythonplon if executable).",
    )
    parser.add_argument(
        "--args-mode",
        metavar="MODE",
        default="file",
        help=(
            "How to invoke the binary: preset 'file' (default, BIN <file>), "
            "'flag' (BIN --file <file>), 'run' (BIN run <file>), or a template "
            "using {bin} and {file}."
        ),
    )
    parser.add_argument(
        "--filter",
        metavar="SUBSTR",
        default=None,
        help="Only run corpus files whose filename contains SUBSTR.",
    )
    parser.add_argument(
        "--tier",
        choices=["t1", "t2", "t3"],
        default=None,
        help="Only run files with the given tier prefix.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of human-readable output.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        metavar="SEC",
        help="Per-file timeout in seconds (default: 10).",
    )
    parser.add_argument(
        "--oracle-python",
        metavar="PATH",
        default=None,
        help="Python executable used as the oracle (default: current interpreter).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print each command before running it (to stderr).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.timeout <= 0:
        print("error: --timeout must be positive", file=sys.stderr)
        return 2

    files = discover(tier=args.tier, substr=args.filter)
    if not files:
        if args.json:
            print(json.dumps({
                "mode": "write-expected" if args.write_expected else "compare",
                "files": [],
                "summary": {"files_total": 0, "files_passed": 0, "files_failed": 0, "checks": 0},
                "error": "no conformance files matched",
            }, indent=2))
        else:
            print("No conformance files matched (tier=%s filter=%s)." % (args.tier, args.filter))
        return 2

    if args.write_expected:
        return cmd_write_expected(files, args)

    binary, error = resolve_binary(args)
    if error:
        print("error: %s" % error, file=sys.stderr)
        return 2

    return cmd_compare(files, args, binary)


if __name__ == "__main__":
    sys.exit(main())
