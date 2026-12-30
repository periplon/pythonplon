#!/usr/bin/env bash
# End-to-end standalone smoke test for a compiled pythonplon binary.
# Uses ONLY builtin modules and embedded shims (zero external Python stdlib dependency).
# Compatible with stock macOS Bash 3.2 as well as Bash 4/5.
# Usage: scripts/smoke-test.sh <binary> [runner-prefix-words...]
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: smoke-test.sh <binary> [runner-prefix...]" >&2
  exit 2
fi

BIN="$1"
shift
RUNNER=()
if [[ $# -gt 0 ]]; then
  RUNNER=("$@")
fi

run_bin() {
  if [[ ${#RUNNER[@]} -gt 0 ]]; then
    if [[ $# -gt 0 ]]; then
      "${RUNNER[@]}" "${BIN}" "$@"
    else
      "${RUNNER[@]}" "${BIN}"
    fi
  else
    if [[ $# -gt 0 ]]; then
      "${BIN}" "$@"
    else
      "${BIN}"
    fi
  fi
}

assert_eq() {
  local label="$1"
  local actual="$2"
  local expected="$3"
  if [[ "${actual}" != "${expected}" ]]; then
    echo "error: smoke test '${label}' failed" >&2
    echo "  expected: ${expected}" >&2
    echo "  actual:   ${actual}" >&2
    exit 1
  fi
}

TMP="$(mktemp -d)"
trap 'rm -rf "${TMP}"' EXIT

# Force standalone mode (ignore any host Python 3.9 stdlib so tests verify self-contained behavior).
export PYTHONPLON_STDLIB="${TMP}/no-stdlib"

# 1. Version flags
assert_eq "--version" "$(run_bin --version)" "Python 3.9.6 (pythonplon)"
assert_eq "-V" "$(run_bin -V)" "Python 3.9.6 (pythonplon)"

# 2. Inline evaluation: comprehensions, BigInt, f-strings
assert_eq "sum-of-squares" "$(run_bin -c 'print(sum(i * i for i in range(10)))')" "285"
assert_eq "bigint" "$(run_bin -c 'print(2 ** 128)')" "340282366920938463463374607431768211456"

# 3. Embedded shims + host Random/Threads/Zlib (no host Python 3.9 Lib/ required)
shim_out="$(run_bin -c 'import math, re, hashlib, os, zlib, _thread
assert len(os.urandom(16)) == 16
m = re.match(r"(\w+)=(\d+)", "k=42")
assert zlib.decompress(zlib.compress(b"pythonplon")) == b"pythonplon"
done = _thread.allocate_lock()
done.acquire()
res = []
def worker():
    res.append(7)
    done.release()
_thread.start_new_thread(worker, ())
done.acquire()
h = hashlib.sha256(b"ok").hexdigest()[:8]
print(f"{math.isqrt(144)}:{m.group(1)}:{m.group(2)}:{h}:{res[0]}")')"
assert_eq "shims-and-threads" "${shim_out}" "12:k:42:2689367b:7"

# 4. File execution, sys.argv, and host filesystem I/O
cat > "${TMP}/hello.py" <<'PY'
import sys
p = sys.argv[1]
with open(p, "w") as f:
    f.write("hello-fs")
with open(p, "r") as f:
    print(f.read(), sys.argv[2])
PY
assert_eq "file-and-fs" "$(run_bin "${TMP}/hello.py" "${TMP}/data.txt" "arg2")" "hello-fs arg2"

# 5. Piped stdin script mode, limits & error exit codes
assert_eq "stdin-pipe" "$(printf 'print(6 * 7)\n' | run_bin)" "42"

set +e
run_bin --max-steps 50 -c 'while True: pass' </dev/null >/dev/null 2>&1
rc_limit=$?
run_bin -c </dev/null >/dev/null 2>&1
rc_usage=$?
run_bin "${TMP}/does-not-exist.py" </dev/null >/dev/null 2>&1
rc_missing=$?
run_bin -c 'def (' </dev/null >/dev/null 2>&1
rc_syntax=$?
set -e

assert_eq "max-steps-rc" "${rc_limit}" "1"
assert_eq "missing-c-arg-rc" "${rc_usage}" "64"
assert_eq "missing-file-rc" "${rc_missing}" "2"
assert_eq "syntax-error-rc" "${rc_syntax}" "1"

echo "smoke-test: PASSED (${BIN})"
