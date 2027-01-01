#!/usr/bin/env bash
# Build and verify release executables for Linux (native linux-x86_64 and cross-compiled linux-arm64).
# Usage: scripts/build-linux.sh <linux-x86_64|linux-arm64|all> [version] [out-dir]
set -euo pipefail

TARGET="${1:?usage: build-linux.sh <linux-x86_64|linux-arm64|all> [version] [out-dir]}"
RAW_VERSION="${2:-}"
RAW_OUT_DIR="${3:-dist}"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
SELF_PATH="${SCRIPT_DIR}/$(basename -- "${BASH_SOURCE[0]}")"

# Resolve caller-provided OUT_DIR relative to caller's cwd BEFORE changing to ROOT_DIR.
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

MAX_GLIBC="${MAX_GLIBC:-2.36}"
MAX_GCC="${MAX_GCC:-12.0.0}"
SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || date +%s)}"
export SOURCE_DATE_EPOCH

if [[ "${TARGET}" == "all" ]]; then
  "${SELF_PATH}" linux-x86_64 "${VERSION}" "${OUT_DIR}"
  "${SELF_PATH}" linux-arm64 "${VERSION}" "${OUT_DIR}"
  exit 0
fi

CLANG_NAME="${BLOOD_CLANG:-clang}"
CLANG="$(command -v "${CLANG_NAME}" 2>/dev/null || true)"
[[ -n "${CLANG}" ]] || { echo "error: clang not found (${CLANG_NAME})" >&2; exit 1; }
command -v blood >/dev/null 2>&1 || { echo "error: blood not found on PATH" >&2; exit 1; }
command -v readelf >/dev/null 2>&1 || { echo "error: readelf (binutils) not found on PATH" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "error: python3 not found on PATH" >&2; exit 1; }

resolve_lld() {
  local clang_major c
  clang_major="$("${CLANG}" --version 2>/dev/null | sed -n 's/.*clang version \([0-9][0-9]*\).*/\1/p' | head -n 1)"
  for c in "ld.lld-${clang_major}" "ld.lld"; do
    if [[ -n "${c}" ]] && command -v "${c}" >/dev/null 2>&1; then
      command -v "${c}"
      return 0
    fi
  done
  echo "error: ld.lld not found on PATH (install lld)" >&2
  exit 1
}

LLD="$(resolve_lld)"

resolve_strip() {
  local target="$1" c
  if [[ "${target}" == "linux-arm64" ]]; then
    for c in aarch64-linux-gnu-strip llvm-strip llvm-strip-19 llvm-strip-18 llvm-strip-16; do
      if command -v "${c}" >/dev/null 2>&1; then
        command -v "${c}"
        return 0
      fi
    done
  else
    for c in llvm-strip llvm-strip-19 llvm-strip-18 llvm-strip-16 strip; do
      if command -v "${c}" >/dev/null 2>&1; then
        command -v "${c}"
        return 0
      fi
    done
  fi
  echo "error: no strip tool found for ${target}" >&2
  exit 1
}

WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

mkdir -p "${OUT_DIR}" "${OUT_DIR}/bin" "${WORK}/cc" "${WORK}/db"
# Expose pinned ld.lld beside BLOOD_CC shims so Blood's sibling linker probe sees it.
ln -s "${LLD}" "${WORK}/cc/ld.lld"

# Generate a clang-* BLOOD_CC wrapper using safe shell quoting (%q) and strict
# separation between compile-only and link-only flags.
make_cc_shim() {
  local shim_path="$1"
  shift
  local compile_flags=()
  local link_flags=()
  local mode="compile"
  local arg
  for arg in "$@"; do
    if [[ "${arg}" == "--" ]]; then
      mode="link"
      continue
    fi
    if [[ "${mode}" == "compile" ]]; then
      compile_flags+=("${arg}")
    else
      link_flags+=("${arg}")
    fi
  done

  {
    printf '#!/usr/bin/env bash\nset -euo pipefail\n'
    printf 'CLANG=%q\nLLD=%q\n' "${CLANG}" "${LLD}"
    printf 'COMPILE_FLAGS=('
    if [[ ${#compile_flags[@]} -gt 0 ]]; then
      for arg in "${compile_flags[@]}"; do printf ' %q' "${arg}"; done
    fi
    printf ' )\n'
    printf 'LINK_FLAGS=('
    if [[ ${#link_flags[@]} -gt 0 ]]; then
      for arg in "${link_flags[@]}"; do printf ' %q' "${arg}"; done
    fi
    printf ' )\n'
    cat <<'EOF'
probe_v=0
probe_only=1
skip_next=0
compile=0
for a in "$@"; do
  if [[ "${skip_next}" == "1" ]]; then
    skip_next=0
    continue
  fi
  case "${a}" in
    -E|--version|-dumpmachine|-print-*|-###) exec "${CLANG}" "$@" ;;
    -v) probe_v=1 ;;
    --target=*) ;;
    --target|-target) skip_next=1 ;;
    -Xlinker|-mllvm|-o) skip_next=1; probe_only=0 ;;
    -c|-S|-M|-MM) compile=1; probe_only=0 ;;
    *) probe_only=0 ;;
  esac
done
if [[ "${probe_v}" == "1" && "${probe_only}" == "1" ]]; then
  exec "${CLANG}" "$@"
fi
if [[ "${compile}" == "1" ]]; then
  before=()
  after=()
  seen_dd=0
  for a in "$@"; do
    if [[ "${seen_dd}" == "0" && "${a}" == "--" ]]; then
      seen_dd=1
      after+=("${a}")
    elif [[ "${seen_dd}" == "1" ]]; then
      after+=("${a}")
    else
      before+=("${a}")
    fi
  done
  exec "${CLANG}" ${before[@]+"${before[@]}"} ${COMPILE_FLAGS[@]+"${COMPILE_FLAGS[@]}"} ${after[@]+"${after[@]}"}
fi
before=()
after=()
seen_dd=0
skip_ld_val=0
for a in "$@"; do
  if [[ "${skip_ld_val}" == "1" ]]; then
    skip_ld_val=0
    continue
  fi
  if [[ "${seen_dd}" == "1" ]]; then
    after+=("${a}")
    continue
  fi
  case "${a}" in
    --) seen_dd=1; after+=("${a}") ;;
    -fuse-ld=*|--ld-path=*) ;;
    --ld-path) skip_ld_val=1 ;;
    *) before+=("${a}") ;;
  esac
done
exec "${CLANG}" "--ld-path=${LLD}" ${LINK_FLAGS[@]+"${LINK_FLAGS[@]}"} ${before[@]+"${before[@]}"} -Wl,-z,nopack-relative-relocs ${after[@]+"${after[@]}"}
EOF
  } > "${shim_path}"
  chmod 0755 "${shim_path}"
}

BIN="${WORK}/pythonplon"
BLOOD_DB="${WORK}/db/${TARGET}"
STRIP_BIN="$(resolve_strip "${TARGET}")"

case "${TARGET}" in
  linux-x86_64)
    TRIPLE="x86_64-unknown-linux-gnu"
    DOCKER_ARCH="amd64"
    EXPECT_MACHINE="Advanced Micro Devices X86-64"
    EXPECT_INTERP="/lib64/ld-linux-x86-64.so.2"
    SHIM="${WORK}/cc/clang-pythonplon-x86_64"
    make_cc_shim "${SHIM}" -Wno-unused-command-line-argument -mno-avx -mno-avx2 -mno-bmi -mno-bmi2 --
    SMOKE_RUNNER=()
    ;;
  linux-arm64)
    TRIPLE="aarch64-unknown-linux-gnu"
    DOCKER_ARCH="arm64"
    EXPECT_MACHINE="AArch64"
    EXPECT_INTERP="/lib/ld-linux-aarch64.so.1"
    SYSROOT="${BLOOD_AARCH64_SYSROOT:-/usr/aarch64-linux-gnu}"
    if [[ ! -e "${SYSROOT}/lib/ld-linux-aarch64.so.1" || ! -e "${SYSROOT}/lib/libc.so.6" ]]; then
      echo "error: aarch64 sysroot missing at ${SYSROOT} (install gcc-aarch64-linux-gnu libc6-dev-arm64-cross)" >&2
      exit 1
    fi
    GCC_DIR="${BLOOD_AARCH64_GCC:-}"
    if [[ -z "${GCC_DIR}" ]]; then
      # Prefer GCC inside the target sysroot first (highest version via sort -V),
      # falling back to host gcc-cross only when sysroot has none.
      for search_root in "${SYSROOT}/usr/lib/gcc/aarch64-linux-gnu" "/usr/lib/gcc-cross/aarch64-linux-gnu"; do
        if [[ -d "${search_root}" ]]; then
          cand="$(find "${search_root}" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | sort -V | while IFS= read -r d; do
            if [[ -e "${d}/crtbeginS.o" || -e "${d}/crtbegin.o" ]]; then
              echo "${d}"
            fi
          done | tail -n 1)"
          if [[ -n "${cand}" ]]; then
            GCC_DIR="${cand}"
            break
          fi
        fi
      done
    fi
    if [[ -z "${GCC_DIR}" ]]; then
      echo "error: aarch64 gcc-cross directory with crtbegin.o not found" >&2
      exit 1
    fi
    QEMU_ARM=""
    for q in qemu-aarch64 qemu-aarch64-static; do
      if command -v "${q}" >/dev/null 2>&1; then
        QEMU_ARM="${q}"
        break
      fi
    done
    if [[ -z "${QEMU_ARM}" ]]; then
      echo "error: qemu-aarch64 not found (install qemu-user)" >&2
      exit 1
    fi
    SHIM="${WORK}/cc/clang-pythonplon-aarch64"
    make_cc_shim "${SHIM}" -- "-B${GCC_DIR}" "-B${SYSROOT}/lib" "-L${GCC_DIR}" "-L${SYSROOT}/lib"
    SMOKE_RUNNER=("${QEMU_ARM}" -L "${SYSROOT}")
    ;;
  *)
    echo "error: unsupported Linux target: ${TARGET}" >&2
    exit 1
    ;;
esac

"${SHIM}" -v >/dev/null 2>&1 || { echo "error: clang shim probe failed: ${SHIM}" >&2; exit 1; }

echo "==> Building pythonplon ${VERSION} for ${TARGET} (${TRIPLE}, BLOOD_CPU=generic)"
BLOOD_DB="${BLOOD_DB}" \
BLOOD_OBJ_CACHE=0 \
BLOOD_DIRECT_LD=0 \
BLOOD_NO_RELR=1 \
BLOOD_CPU="generic" \
BLOOD_CC="${SHIM}" \
  blood build --target "${TRIPLE}" pythonplon.cli.main -o "${BIN}"

"${STRIP_BIN}" --strip-unneeded "${BIN}"
chmod 0755 "${BIN}"

echo "==> Verifying ELF headers, DT_RELR absence, GLIBC <= ${MAX_GLIBC}, GCC <= ${MAX_GCC}, and DT_NEEDED"
elf_hdr="$(LC_ALL=C readelf -h "${BIN}")"
elf_phdr="$(LC_ALL=C readelf -l "${BIN}")"
elf_dyn="$(LC_ALL=C readelf -d "${BIN}")"
elf_ver="$(LC_ALL=C readelf -V "${BIN}")"

grep -q "Class:.*ELF64" <<< "${elf_hdr}"
grep -q "Machine:.*${EXPECT_MACHINE}" <<< "${elf_hdr}"
grep -Fq "Requesting program interpreter: ${EXPECT_INTERP}" <<< "${elf_phdr}"

if grep -qE '\((RELR|RELRSZ|RELRENT)\)' <<< "${elf_dyn}"; then
  echo "error: DT_RELR section detected in ${BIN}" >&2
  exit 1
fi
if grep -q 'GLIBC_ABI_DT_RELR' <<< "${elf_ver}"; then
  echo "error: GLIBC_ABI_DT_RELR symbol requirement detected in ${BIN}" >&2
  exit 1
fi
if grep -q 'GLIBC_PRIVATE' <<< "${elf_ver}"; then
  echo "error: GLIBC_PRIVATE symbol requirement detected in ${BIN}" >&2
  exit 1
fi

max_glibc_found="$(grep -oE 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' <<< "${elf_ver}" | sed 's/GLIBC_//' | sort -V | tail -n 1 || true)"
echo "    max GLIBC version: ${max_glibc_found:-none}"
if [[ -z "${max_glibc_found}" ]]; then
  echo "error: failed to detect any GLIBC symbol version in ${BIN}" >&2
  exit 1
fi
if [[ "$(printf '%s\n%s\n' "${MAX_GLIBC}" "${max_glibc_found}" | sort -V | tail -n 1)" != "${MAX_GLIBC}" ]]; then
  echo "error: GLIBC version ${max_glibc_found} exceeds ceiling ${MAX_GLIBC}" >&2
  exit 1
fi

max_gcc_found="$(grep -oE 'GCC_[0-9]+\.[0-9]+(\.[0-9]+)?' <<< "${elf_ver}" | sed 's/GCC_//' | sort -V | tail -n 1 || true)"
echo "    max GCC version:   ${max_gcc_found:-none}"
if [[ -n "${max_gcc_found}" ]]; then
  if [[ "$(printf '%s\n%s\n' "${MAX_GCC}" "${max_gcc_found}" | sort -V | tail -n 1)" != "${MAX_GCC}" ]]; then
    echo "error: GCC symbol version ${max_gcc_found} exceeds ceiling ${MAX_GCC}" >&2
    exit 1
  fi
fi

needed_libs="$(awk -F'[][]' '/\(NEEDED\)/ {print $2}' <<< "${elf_dyn}")"
grep -qx 'libc\.so\.6' <<< "${needed_libs}" || {
  echo "error: expected libc.so.6 in DT_NEEDED for ${BIN}" >&2
  exit 1
}
bad_libs="$(grep -vE '^(libc\.so\.6|libm\.so\.6|libpthread\.so\.0|libdl\.so\.2|librt\.so\.1|libgcc_s\.so\.1|ld-linux-(x86-64|aarch64)\.so\.[12])$' <<< "${needed_libs}" || true)"
if [[ -n "${bad_libs}" ]]; then
  echo "error: unexpected NEEDED shared libraries in ${BIN}:" >&2
  echo "${bad_libs}" >&2
  exit 1
fi

echo "==> Running smoke test (${SMOKE_RUNNER[*]:-native})"
if [[ ${#SMOKE_RUNNER[@]} -gt 0 ]]; then
  "${SCRIPT_DIR}/smoke-test.sh" "${BIN}" "${SMOKE_RUNNER[@]}"
else
  "${SCRIPT_DIR}/smoke-test.sh" "${BIN}"
fi

# Export raw stripped binary for zero-recompile multi-arch Docker image packaging
cp "${BIN}" "${OUT_DIR}/bin/pythonplon-linux-${DOCKER_ARCH}"
chmod 0755 "${OUT_DIR}/bin/pythonplon-linux-${DOCKER_ARCH}"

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
