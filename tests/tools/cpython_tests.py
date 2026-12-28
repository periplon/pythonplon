#!/usr/bin/env python3
"""Runs the vendored CPython v3.9.6 test files with the pythonplon binary."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEST_DIR = ROOT / "tests" / "cpython"
RAN_RE = re.compile(r"^Ran (\d+) tests$", re.MULTILINE)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=str(ROOT / "pythonplon"))
    args = ap.parse_args()
    files = sorted(TEST_DIR.glob("test_*.py"))
    total_tests = 0
    passed_files = 0
    failed = []
    for path in files:
        proc = subprocess.run([args.bin, str(path)], capture_output=True, text=True, timeout=120)
        out = proc.stdout + proc.stderr
        ran = RAN_RE.search(out)
        ok = proc.returncode == 0 and ran is not None and "\nOK" in ("\n" + out)
        n = int(ran.group(1)) if ran else 0
        if ok:
            passed_files += 1
            total_tests += n
            print(f"PASS {path.name} ({n} tests)")
        else:
            failed.append(path.name)
            print(f"FAIL {path.name} rc={proc.returncode}")
            print(out[-500:])
    print(f"SUMMARY files_passed={passed_files} files_failed={len(failed)} files_total={len(files)} tests_passed={total_tests}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
