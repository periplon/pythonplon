#!/usr/bin/env bash
# Build and verify release executables for macOS (native macos-arm64 and cross-compiled macos-x86_64).
# Usage: scripts/build-macos.sh <macos-arm64|macos-x86_64|all> [version] [out-dir]
set -euo pipefail

TARGET="${1:?usage: build-macos.sh <macos-arm64|macos-x86_64|all> [version] [out-dir]}"
RAW_VERSION="${2:-}"
RAW_OUT_DIR="${3:-dist}"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
SELF_PATH="${SCRIPT_DIR}/$(basename -- "${BASH_SOURCE[0]}")"

if [[ "${RAW_OUT_DIR}" == /* ]]; then
  OUT_DIR="${RAW_OUT_DIR}"
else
  OUT_DIR="$(pwd)/${RAW_OUT_DIR}"
fi

cd "${ROOT_DIR}"

VERSION="${RAW_VERSION:-$(awk -F'"' '/^[[:space:]]*version:/ {print $2; exit}' package.blood)}"
VERSION="${VERSION#v}"
if [[ ! "${VERSION}" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$ ]]; then
  echo "error: invalid version: '${VERSION}'" >&2
  exit 1
fi

SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || date +%s)}"
export SOURCE_DATE_EPOCH
REQUIRE_ROSETTA="${REQUIRE_ROSETTA:-0}"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "error: build-macos.sh must run on macOS (got $(uname -s))" >&2
  exit 1
fi

if [[ "${TARGET}" == "all" ]]; then
  "${SELF_PATH}" macos-arm64 "${VERSION}" "${OUT_DIR}"
  "${SELF_PATH}" macos-x86_64 "${VERSION}" "${OUT_DIR}"
  exit 0
fi

for tool in blood strip codesign lipo otool python3; do
  command -v "${tool}" >/dev/null 2>&1 || { echo "error: missing required tool: ${tool}" >&2; exit 1; }
done

WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

mkdir -p "${OUT_DIR}"
BIN="${WORK}/pythonplon"
BLOOD_DB="${WORK}/blood-db-${TARGET}"

case "${TARGET}" in
  macos-arm64)
    TRIPLE="arm64-apple-darwin"
    EXPECT_ARCH="arm64"
    BUILD_CPU=""
    SMOKE_RUNNER=()
    ;;
  macos-x86_64)
    TRIPLE="x86_64-apple-darwin"
    EXPECT_ARCH="x86_64"
    BUILD_CPU="generic"
    SMOKE_RUNNER=(arch -x86_64)
    ;;
  *)
    echo "error: unsupported macOS target: ${TARGET}" >&2
    exit 1
    ;;
esac

echo "==> Building pythonplon ${VERSION} for ${TARGET} (${TRIPLE})"
if [[ -n "${BUILD_CPU}" ]]; then
  BLOOD_DB="${BLOOD_DB}" BLOOD_OBJ_CACHE=0 BLOOD_CPU="${BUILD_CPU}" \
    blood build --target "${TRIPLE}" pythonplon.cli.main -o "${BIN}"
else
  BLOOD_DB="${BLOOD_DB}" BLOOD_OBJ_CACHE=0 \
    blood build --target "${TRIPLE}" pythonplon.cli.main -o "${BIN}"
fi

# Strip local symbols BEFORE ad-hoc codesign (stripping invalidates Mach-O signatures on arm64).
strip -x "${BIN}"
chmod 0755 "${BIN}"
codesign --force --sign - --timestamp=none "${BIN}"
codesign --verify --strict --verbose=2 "${BIN}"

echo "==> Verifying Mach-O architecture and system-only dylib links"
actual_arch="$(lipo -archs "${BIN}")"
if [[ "${actual_arch}" != "${EXPECT_ARCH}" ]]; then
  echo "error: expected Mach-O arch '${EXPECT_ARCH}', got '${actual_arch}'" >&2
  exit 1
fi

otool_out="$(otool -L "${BIN}")"
dylibs="$(tail -n +2 <<< "${otool_out}" | awk 'NF {print $1}')"
grep -qx '/usr/lib/libSystem\.B\.dylib' <<< "${dylibs}" || {
  echo "error: expected /usr/lib/libSystem.B.dylib in otool -L output" >&2
  exit 1
}
bad_dylibs="$(grep -vE '^(/usr/lib/|/System/Library/)' <<< "${dylibs}" || true)"
if [[ -n "${bad_dylibs}" ]]; then
  echo "error: non-system dylib dependencies leaked into ${BIN}:" >&2
  echo "${bad_dylibs}" >&2
  exit 1
fi
otool -l "${BIN}" | grep -A3 LC_BUILD_VERSION || true

if [[ "${TARGET}" == "macos-arm64" ]]; then
  echo "==> Running native smoke test"
  "${SCRIPT_DIR}/smoke-test.sh" "${BIN}"
else
  if arch -x86_64 /usr/bin/true 2>/dev/null; then
    echo "==> Running x86_64 smoke test under Rosetta 2"
    "${SCRIPT_DIR}/smoke-test.sh" "${BIN}" "${SMOKE_RUNNER[@]}"
  elif [[ "${REQUIRE_ROSETTA}" == "1" ]]; then
    echo "error: Rosetta 2 is required (REQUIRE_ROSETTA=1) but unavailable" >&2
    exit 1
  else
    echo "==> Note: Rosetta 2 unavailable; verified Mach-O x86_64 header, dylibs, and ad-hoc signature"
  fi
fi

PKG_NAME="pythonplon-${VERSION}-${TARGET}"
ARCHIVE="${OUT_DIR}/${PKG_NAME}.tar.gz"
pkg_args=(
  --format tar.gz
  --root-name "${PKG_NAME}"
  --mtime "${SOURCE_DATE_EPOCH}"
  --out "${ARCHIVE}"
  --exec "${BIN}:pythonplon"
  --file "README.md:README.md"
)
if [[ -f LICENSE ]]; then
  pkg_args+=(--file "LICENSE:LICENSE")
fi

python3 "${SCRIPT_DIR}/package-archive.py" "${pkg_args[@]}"
echo "==> Done: ${ARCHIVE}"
