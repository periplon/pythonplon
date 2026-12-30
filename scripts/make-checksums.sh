#!/usr/bin/env bash
# Generate and verify a unified SHA256SUMS.txt across all 5 OS/arch release archives.
# Fails closed if any expected archive is missing/empty/symlink OR if unexpected archives exist.
# Usage: scripts/make-checksums.sh [version] [dist-dir]
set -euo pipefail

RAW_VERSION="${1:-}"
RAW_DIST_DIR="${2:-dist}"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

if [[ "${RAW_DIST_DIR}" == /* ]]; then
  DIST_DIR="${RAW_DIST_DIR}"
else
  DIST_DIR="$(pwd)/${RAW_DIST_DIR}"
fi

VERSION="${RAW_VERSION:-$(awk -F'"' '/^[[:space:]]*version:/ {print $2; exit}' "${ROOT_DIR}/package.blood")}"
VERSION="${VERSION#v}"
if [[ ! "${VERSION}" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$ ]]; then
  echo "error: invalid version: '${VERSION}'" >&2
  exit 1
fi

expected=(
  "pythonplon-${VERSION}-linux-arm64.tar.gz"
  "pythonplon-${VERSION}-linux-x86_64.tar.gz"
  "pythonplon-${VERSION}-macos-arm64.tar.gz"
  "pythonplon-${VERSION}-macos-x86_64.tar.gz"
  "pythonplon-${VERSION}-windows-x86_64.zip"
)

if command -v sha256sum >/dev/null 2>&1; then
  sha_cmd=(sha256sum)
  check_cmd=(sha256sum -c)
elif command -v shasum >/dev/null 2>&1; then
  sha_cmd=(shasum -a 256)
  check_cmd=(shasum -a 256 -c)
else
  echo "error: neither sha256sum nor shasum found on PATH" >&2
  exit 1
fi

(
  cd "${DIST_DIR}"
  for f in "${expected[@]}"; do
    if [[ ! -f "${f}" || -L "${f}" || ! -s "${f}" ]]; then
      echo "error: missing, symlinked, or empty release archive: ${DIST_DIR}/${f}" >&2
      exit 1
    fi
  done

  # Reject any unexpected archive files in DIST_DIR so release publishing stays strictly bounded.
  shopt -s nullglob
  for found in *.tar.gz *.zip; do
    is_expected=0
    for exp in "${expected[@]}"; do
      if [[ "${found}" == "${exp}" ]]; then
        is_expected=1
        break
      fi
    done
    if [[ "${is_expected}" == "0" ]]; then
      echo "error: unexpected archive present in ${DIST_DIR}: ${found}" >&2
      exit 1
    fi
  done

  LC_ALL=C "${sha_cmd[@]}" "${expected[@]}" > SHA256SUMS.txt

  line_count="$(wc -l < SHA256SUMS.txt | tr -d ' ')"
  if [[ "${line_count}" -ne "${#expected[@]}" ]]; then
    echo "error: expected ${#expected[@]} checksum lines, got ${line_count}" >&2
    exit 1
  fi

  "${check_cmd[@]}" SHA256SUMS.txt
)

echo "==> Generated and verified ${DIST_DIR}/SHA256SUMS.txt"
cat "${DIST_DIR}/SHA256SUMS.txt"
