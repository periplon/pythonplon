#!/usr/bin/env bash
# Install the pinned Blood compiler toolchain with fail-closed SHA-256 and tar-safety verification.
#
# Usage: scripts/install-blood.sh [--fresh] [install-dir]
#
# Environment:
#   BLOOD_INSTALL_DIR    Default install destination (when [install-dir] is omitted)
#   BLOOD_ARCHIVE_CACHE  Optional path to a cached .tar.gz archive; ALWAYS SHA-256 verified
#                        before extraction (and populated on miss for future runs).
set -euo pipefail

FRESH=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --fresh)
      FRESH=1
      shift
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "error: unknown option: $1" >&2
      exit 2
      ;;
    *)
      break
      ;;
  esac
done

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source-path=SCRIPTDIR
# shellcheck source=blood-toolchain.env
source "${SCRIPT_DIR}/blood-toolchain.env"

platform="$(uname -sm)"
case "${platform}" in
  "Linux x86_64")  host="linux-x86_64"; expected_sha="${BLOOD_SHA256_LINUX_X86_64}" ;;
  "Linux aarch64") host="linux-arm64";  expected_sha="${BLOOD_SHA256_LINUX_ARM64}" ;;
  "Darwin arm64")  host="macos-arm64";  expected_sha="${BLOOD_SHA256_MACOS_ARM64}" ;;
  *)
    echo "error: unsupported Blood host platform: ${platform}" >&2
    exit 1
    ;;
esac

if [[ ! "${expected_sha}" =~ ^[0-9a-f]{64}$ ]]; then
  echo "error: malformed expected SHA-256 in blood-toolchain.env: '${expected_sha}'" >&2
  exit 1
fi

INSTALL_DIR="${1:-${BLOOD_INSTALL_DIR:-${HOME}/.local/blood-${BLOOD_VERSION}}}"
if [[ "${INSTALL_DIR}" =~ ^/+$ ]]; then
  echo "error: unsafe install directory path: '${INSTALL_DIR}'" >&2
  exit 1
fi
case "${INSTALL_DIR}" in
  ""|"/"|"."|".."|*/.|*/..|../*|*/../*)
    echo "error: unsafe install directory path: '${INSTALL_DIR}'" >&2
    exit 1
    ;;
esac

# Canonicalize parent directory so INSTALL_DIR is always absolute.
parent_dir="$(dirname -- "${INSTALL_DIR}")"
base_name="$(basename -- "${INSTALL_DIR}")"
case "${base_name}" in
  ""|"/"|"."|"..")
    echo "error: unsafe install directory basename: '${base_name}'" >&2
    exit 1
    ;;
esac
mkdir -p "${parent_dir}"
abs_parent="$(cd -- "${parent_dir}" && pwd)"
INSTALL_DIR="${abs_parent}/${base_name}"
if [[ "${INSTALL_DIR}" == "/" ]]; then
  echo "error: refusing to install to root directory '/'" >&2
  exit 1
fi

sha256_of() {
  local file="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${file}" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "${file}" | awk '{print tolower($1)}'
  else
    echo "error: neither sha256sum nor shasum found on PATH" >&2
    exit 1
  fi
}

is_complete_install() {
  local dir="$1"
  [[ -d "${dir}" && ! -L "${dir}" && \
     -f "${dir}/blood" && ! -L "${dir}/blood" && -x "${dir}/blood" && \
     -d "${dir}/std-store" && ! -L "${dir}/std-store" && \
     -f "${dir}/std-store/sysroot.k2" && ! -L "${dir}/std-store/sysroot.k2" && \
     -s "${dir}/std-store/sysroot.k2" && \
     -f "${dir}/.blood-sha256" && ! -L "${dir}/.blood-sha256" && \
     "$(cat "${dir}/.blood-sha256")" == "${expected_sha}" ]]
}

verify_tar_safety() {
  local tar_file="$1"
  local tv_out tz_out entry type_ch path_entry
  tv_out="$(tar -tvzf "${tar_file}")"
  tz_out="$(tar -tzf "${tar_file}")"
  if [[ -z "${tv_out}" || -z "${tz_out}" ]]; then
    echo "error: archive listing is empty: ${tar_file}" >&2
    exit 1
  fi

  # Reject non-regular/non-dir entries, symlinks, and bsdtar hardlink listings (" link to ").
  while IFS= read -r entry; do
    type_ch="${entry:0:1}"
    case "${type_ch}" in
      -|d) ;;
      *)
        echo "error: archive contains unsafe non-regular/non-directory entry: ${entry}" >&2
        exit 1
        ;;
    esac
    case "${entry}" in
      *" link to "*|*" -> "*)
        echo "error: archive contains unsafe link entry: ${entry}" >&2
        exit 1
        ;;
    esac
  done <<< "${tv_out}"

  while IFS= read -r path_entry; do
    case "${path_entry}" in
      /*|\\*|[A-Za-z]:*|..|../*|*/..|*/../*)
        echo "error: archive contains unsafe member path: ${path_entry}" >&2
        exit 1
        ;;
    esac
  done <<< "${tz_out}"
}

if [[ "${FRESH}" == "0" ]] && is_complete_install "${INSTALL_DIR}"; then
  echo "Using verified Blood ${BLOOD_VERSION} installation at ${INSTALL_DIR}"
else
  tmp="$(mktemp -d "${abs_parent}/blood-stage.XXXXXX")"
  cleanup() {
    local rc=$?
    if [[ -n "${tmp:-}" && -d "${tmp}" ]]; then
      if [[ -d "${tmp}/install/std-store" && ! -L "${tmp}/install/std-store" ]]; then
        find -P "${tmp}/install/std-store" -type d -exec chmod u+w {} + 2>/dev/null || true
      fi
      rm -rf "${tmp}" || true
    fi
    return "${rc}"
  }
  trap cleanup EXIT

  archive="blood-${BLOOD_VERSION}-${host}.tar.gz"
  archive_path="${tmp}/${archive}"
  cache_path="${BLOOD_ARCHIVE_CACHE:-}"
  used_cache=0

  if [[ -n "${cache_path}" && -f "${cache_path}" && ! -L "${cache_path}" ]]; then
    echo "Checking cached archive ${cache_path}..."
    # Copy to private staging path BEFORE hashing to prevent cache TOCTOU.
    cp "${cache_path}" "${archive_path}"
    cached_sha="$(sha256_of "${archive_path}")"
    if [[ "${cached_sha}" == "${expected_sha}" ]]; then
      used_cache=1
      echo "Verified cached archive SHA-256: ${cached_sha}"
    else
      echo "warning: cached archive SHA-256 mismatch (got ${cached_sha}), re-downloading" >&2
      rm -f "${archive_path}" "${cache_path}"
    fi
  fi

  if [[ "${used_cache}" == "0" ]]; then
    url="${BLOOD_RELEASE_BASE}/${archive}"
    echo "Downloading ${url}..."
    curl --proto '=https' --proto-redir '=https' --tlsv1.2 --max-redirs 5 \
      -fsSL --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 300 \
      "${url}" -o "${archive_path}"

    actual_sha="$(sha256_of "${archive_path}")"
    if [[ "${actual_sha}" != "${expected_sha}" ]]; then
      echo "error: SHA-256 mismatch for ${archive}" >&2
      echo "  expected: ${expected_sha}" >&2
      echo "  actual:   ${actual_sha}" >&2
      exit 1
    fi
    echo "Verified downloaded SHA-256 for ${archive}: ${actual_sha}"

    if [[ -n "${cache_path}" ]]; then
      mkdir -p "$(dirname -- "${cache_path}")"
      cp "${archive_path}" "${cache_path}.tmp.$$"
      mv "${cache_path}.tmp.$$" "${cache_path}"
    fi
  fi

  verify_tar_safety "${archive_path}"

  mkdir -m 0755 "${tmp}/install"
  tar_ver="$(tar --version 2>/dev/null || true)"
  if [[ "${tar_ver}" == *"GNU tar"* || "${tar_ver}" == *"bsdtar"* ]]; then
    tar --no-same-owner --no-same-permissions -xzf "${archive_path}" -C "${tmp}/install"
  else
    tar -xzf "${archive_path}" -C "${tmp}/install"
  fi

  printf '%s\n' "${expected_sha}" > "${tmp}/install/.blood-sha256"
  chmod 0644 "${tmp}/install/.blood-sha256"

  if ! is_complete_install "${tmp}/install"; then
    echo "error: archive ${archive} missing executable blood or std-store/sysroot.k2" >&2
    exit 1
  fi

  if [[ ! -L "${INSTALL_DIR}" && -d "${INSTALL_DIR}/std-store" && ! -L "${INSTALL_DIR}/std-store" ]]; then
    find -P "${INSTALL_DIR}/std-store" -type d -exec chmod u+w {} + 2>/dev/null || true
  fi
  rm -rf "${INSTALL_DIR}"
  mv "${tmp}/install" "${INSTALL_DIR}"
fi

if [[ -n "${GITHUB_PATH:-}" ]]; then
  echo "${INSTALL_DIR}" >> "${GITHUB_PATH}"
fi

"${INSTALL_DIR}/blood" --version
