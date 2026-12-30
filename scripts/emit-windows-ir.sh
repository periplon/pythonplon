#!/usr/bin/env bash
# Cross-emit x86_64-pc-windows-msvc LLVM IR shards on Linux/macOS for Windows MSVC linking.
# Usage: scripts/emit-windows-ir.sh [out-ir-dir]
set -euo pipefail

RAW_OUT_IR_DIR="${1:-build/windows-ir}"
if [[ "${RAW_OUT_IR_DIR}" =~ ^/+$ ]]; then
  echo "error: unsafe output directory path: '${RAW_OUT_IR_DIR}'" >&2
  exit 1
fi
case "${RAW_OUT_IR_DIR}" in
  ""|"/"|"."|".."|*/.|*/..|../*|*/../*)
    echo "error: unsafe output directory path: '${RAW_OUT_IR_DIR}'" >&2
    exit 1
    ;;
esac

if [[ "${RAW_OUT_IR_DIR}" == /* ]]; then
  OUT_IR_DIR="${RAW_OUT_IR_DIR}"
else
  OUT_IR_DIR="$(pwd)/${RAW_OUT_IR_DIR}"
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
cd "${ROOT_DIR}"

command -v blood >/dev/null 2>&1 || { echo "error: blood not found on PATH" >&2; exit 1; }

WORK_DB="$(mktemp -d)"
trap 'rm -rf "${WORK_DB}"' EXIT

rm -rf "${OUT_IR_DIR}"
mkdir -p "${OUT_IR_DIR}"

echo "==> Cross-emitting x86_64-pc-windows-msvc LLVM IR (BLOOD_CPU=generic)"
BLOOD_DB="${WORK_DB}" BLOOD_OBJ_CACHE=0 BLOOD_CPU="generic" \
  blood build --emit ir --target x86_64-pc-windows-msvc pythonplon.cli.main -o "${OUT_IR_DIR}"

if [[ ! -s "${OUT_IR_DIR}/MANIFEST.txt" ]]; then
  echo "error: MANIFEST.txt missing or empty in ${OUT_IR_DIR}" >&2
  exit 1
fi

shard_count="$(find "${OUT_IR_DIR}" -maxdepth 2 -type f -name '*.ll' | wc -l | tr -d ' ')"
if [[ "${shard_count}" -eq 0 ]]; then
  echo "error: no .ll shards emitted into ${OUT_IR_DIR}" >&2
  exit 1
fi

echo "==> Emitted ${shard_count} Windows MSVC LLVM IR shards into ${OUT_IR_DIR}"
head -n 8 "${OUT_IR_DIR}/MANIFEST.txt"
