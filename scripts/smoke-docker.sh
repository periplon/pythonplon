#!/usr/bin/env bash
# End-to-end hardened container smoke test for pythonplon Docker images.
# Usage: scripts/smoke-docker.sh <image-ref> <expected-arch: amd64|arm64> [variant: distroless|slim]
set -euo pipefail

IMG="${1:?usage: smoke-docker.sh <image-ref> <amd64|arm64> [distroless|slim]}"
EXPECT_ARCH="${2:?usage: smoke-docker.sh <image-ref> <amd64|arm64> [distroless|slim]}"
VARIANT="${3:-distroless}"

assert_eq() {
  local label="$1"
  local actual="$2"
  local expected="$3"
  if [[ "${actual}" != "${expected}" ]]; then
    echo "error: docker smoke '${label}' failed for ${IMG}" >&2
    echo "  expected: ${expected}" >&2
    echo "  actual:   ${actual}" >&2
    exit 1
  fi
}

echo "==> Inspecting ${IMG} (expect arch=${EXPECT_ARCH}, variant=${VARIANT})"
actual_arch="$(docker inspect --format '{{.Architecture}}' "${IMG}")"
actual_user="$(docker inspect --format '{{.Config.User}}' "${IMG}")"
actual_workdir="$(docker inspect --format '{{.Config.WorkingDir}}' "${IMG}")"
assert_eq "arch" "${actual_arch}" "${EXPECT_ARCH}"
assert_eq "user" "${actual_user}" "65532:65532"
assert_eq "workdir" "${actual_workdir}" "/work"

PLATFORM="linux/${EXPECT_ARCH}"

# 1. Default CMD (--version)
assert_eq "default-cmd" \
  "$(docker run --rm --platform "${PLATFORM}" "${IMG}")" \
  "Python 3.9.6 (pythonplon)"

# 2. Inline -c execution
assert_eq "inline-c" \
  "$(docker run --rm --platform "${PLATFORM}" "${IMG}" -c 'print(sum(i * i for i in range(10)))')" \
  "285"

# 3. Verify non-root user 65532:65532 can write inside default /work without a bind mount
assert_eq "workdir-writable" \
  "$(docker run --rm --platform "${PLATFORM}" "${IMG}" -c 'open("probe.txt", "w").write("ok"); print(open("probe.txt").read())')" \
  "ok"

# 4. Hardened sandbox execution: read-only rootfs, dropped caps, no-new-privileges,
#    sized tmpfs /tmp with mode=1777, mounted read-only script using bundled Python 3.9 stdlib
TMP="$(mktemp -d)"
trap 'rm -rf "${TMP}"' EXIT
chmod 0755 "${TMP}"
cat > "${TMP}/smoke.py" <<'PY'
import json, math, re, sys, tempfile, threading
assert sys.argv == ["smoke.py", "ok"], sys.argv
assert math.isqrt(144) == 12
assert re.match(r"p(\w+)", "pythonplon").group(1) == "ythonplon"
out = []
t = threading.Thread(target=lambda: out.append(42))
t.start()
t.join()
assert out == [42]
with tempfile.NamedTemporaryFile(mode="w+") as f:
    f.write("hi")
    f.seek(0)
    assert f.read() == "hi"
print(json.dumps({"ok": True, "arg": sys.argv[1]}))
PY
chmod 0644 "${TMP}/smoke.py"

sandbox_out="$(docker run --rm --platform "${PLATFORM}" \
  --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,mode=1777,size=64m --network=none \
  -v "${TMP}:/work:ro" "${IMG}" smoke.py ok)"
assert_eq "hardened-script" "${sandbox_out}" '{"ok": true, "arg": "ok"}'

# 5. Step budget enforcement (--max-steps must terminate with exact exit code 1)
set +e
docker run --rm --platform "${PLATFORM}" "${IMG}" --max-steps 50 -c 'while True: pass' >/dev/null 2>&1
rc_limit=$?
set -e
assert_eq "max-steps-rc" "${rc_limit}" "1"

# 6. Variant-specific security/capability checks
if [[ "${VARIANT}" == "distroless" ]]; then
  if docker run --rm --platform "${PLATFORM}" --entrypoint /bin/sh "${IMG}" -c 'echo bad' >/dev/null 2>&1; then
    echo "error: unexpected /bin/sh present in distroless image ${IMG}" >&2
    exit 1
  fi
elif [[ "${VARIANT}" == "slim" ]]; then
  slim_out="$(docker run --rm --platform "${PLATFORM}" "${IMG}" -c 'import sqlite3
con = sqlite3.connect(":memory:")
cur = con.cursor()
cur.execute("SELECT 21 * 2")
print(cur.fetchone()[0])')"
  assert_eq "slim-sqlite3" "${slim_out}" "42"

  # Assert zero SUID/SGID binaries exist across the entire rootfs (fail-closed as root)
  suid_bins="$(docker run --rm --platform "${PLATFORM}" --user 0:0 --entrypoint /bin/sh "${IMG}" -c 'find / -xdev -perm /6000 -type f')"
  if [[ -n "${suid_bins}" ]]; then
    echo "error: unexpected SUID/SGID binaries in slim image ${IMG}:" >&2
    echo "${suid_bins}" >&2
    exit 1
  fi
else
  echo "error: unknown variant: ${VARIANT}" >&2
  exit 2
fi

echo "smoke-docker: PASSED (${IMG}, ${PLATFORM}, ${VARIANT})"
