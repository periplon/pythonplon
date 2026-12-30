#!/usr/bin/env python3
"""Deterministic cross-platform release archiver (.tar.gz and .zip).

Produces reproducible archives with normalized ownership, permissions, member
ordering, and timestamps across Linux, macOS (BSD tar), and Windows.

Usage:
    python3 scripts/package-archive.py \
        --format tar.gz \
        --root-name pythonplon-0.1.0-linux-x86_64 \
        --mtime 1700000000 \
        --out dist/pythonplon-0.1.0-linux-x86_64.tar.gz \
        --exec /tmp/pythonplon:pythonplon \
        --file README.md:README.md
"""

import argparse
import gzip
import io
import os
import stat
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import List, Tuple

# ZIP epoch floor: 1980-01-01 00:00:00 UTC
ZIP_MIN_EPOCH = 315532800


def parse_entry(spec: str, executable: bool) -> Tuple[Path, str, bool]:
    # Split on the LAST colon so Windows drive letters like C:\path\foo.exe:pythonplon.exe work.
    if ":" not in spec:
        raise ValueError(f"entry must have format SRC:ARC_NAME, got: {spec!r}")
    src_str, arc_name = spec.rsplit(":", 1)
    if not src_str or not arc_name:
        raise ValueError(f"empty source or archive name in: {spec!r}")
    if arc_name.startswith(("/", "\\")) or ":" in arc_name:
        raise ValueError(f"unsafe archive member path: {arc_name!r}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in arc_name):
        raise ValueError(f"control characters in archive member path: {arc_name!r}")
    arc_clean = arc_name.replace("\\", "/")
    parts = arc_clean.split("/")
    if any(seg in ("", ".", "..") for seg in parts):
        raise ValueError(f"unsafe archive member path segments: {arc_name!r}")
    src = Path(src_str)
    if not src.is_file():
        raise FileNotFoundError(f"source file not found: {src}")
    return src, arc_clean, executable


def build_tar_gz(out_path: Path, root_name: str, entries: List[Tuple[Path, str, bool]], mtime: int) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sorted_entries = sorted(entries, key=lambda item: item[1])

    with open(out_path, "wb") as raw_fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_fh, compresslevel=9, mtime=0) as gz_fh:
            with tarfile.open(fileobj=gz_fh, mode="w", format=tarfile.PAX_FORMAT) as tf:
                root_info = tarfile.TarInfo(name=root_name)
                root_info.type = tarfile.DIRTYPE
                root_info.mode = 0o755
                root_info.uid = 0
                root_info.gid = 0
                root_info.uname = ""
                root_info.gname = ""
                root_info.mtime = mtime
                tf.addfile(root_info)

                for src, arc_name, is_exec in sorted_entries:
                    data = src.read_bytes()
                    info = tarfile.TarInfo(name=f"{root_name}/{arc_name}")
                    info.type = tarfile.REGTYPE
                    info.size = len(data)
                    info.mode = 0o755 if is_exec else 0o644
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    info.mtime = mtime
                    tf.addfile(info, fileobj=io.BytesIO(data))


def build_zip(out_path: Path, root_name: str, entries: List[Tuple[Path, str, bool]], mtime: int) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sorted_entries = sorted(entries, key=lambda item: item[1])
    gm = time.gmtime(max(mtime, ZIP_MIN_EPOCH))
    date_time = (gm.tm_year, gm.tm_mon, gm.tm_mday, gm.tm_hour, gm.tm_min, gm.tm_sec)

    with zipfile.ZipFile(out_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for src, arc_name, is_exec in sorted_entries:
            zi = zipfile.ZipInfo(filename=f"{root_name}/{arc_name}", date_time=date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 3  # Unix permissions preserved in external_attr
            mode = (stat.S_IFREG | (0o755 if is_exec else 0o644)) << 16
            zi.external_attr = mode
            zf.writestr(zi, src.read_bytes())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Create a deterministic release archive.")
    ap.add_argument("--format", required=True, choices=["tar.gz", "zip"])
    ap.add_argument("--root-name", required=True, help="Top-level directory inside archive")
    ap.add_argument("--mtime", type=int, required=True, help="Unix epoch seconds for entries")
    ap.add_argument("--out", required=True, help="Output archive path")
    ap.add_argument("--exec", dest="execs", action="append", default=[], help="Executable file SRC:NAME")
    ap.add_argument("--file", dest="files", action="append", default=[], help="Regular file SRC:NAME")
    args = ap.parse_args(argv)

    if (
        "/" in args.root_name
        or "\\" in args.root_name
        or ":" in args.root_name
        or args.root_name in ("", ".", "..")
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in args.root_name)
    ):
        print(f"error: invalid --root-name: {args.root_name!r}", file=sys.stderr)
        return 2

    entries: List[Tuple[Path, str, bool]] = []
    seen = set()
    for spec in args.execs:
        e = parse_entry(spec, executable=True)
        if e[1] in seen:
            print(f"error: duplicate archive member: {e[1]}", file=sys.stderr)
            return 2
        seen.add(e[1])
        entries.append(e)
    for spec in args.files:
        e = parse_entry(spec, executable=False)
        if e[1] in seen:
            print(f"error: duplicate archive member: {e[1]}", file=sys.stderr)
            return 2
        seen.add(e[1])
        entries.append(e)

    if not entries:
        print("error: at least one --exec or --file entry is required", file=sys.stderr)
        return 2

    out_path = Path(args.out)
    if args.format == "tar.gz":
        build_tar_gz(out_path, args.root_name, entries, args.mtime)
    else:
        build_zip(out_path, args.root_name, entries, args.mtime)

    print(f"packaged {out_path} ({os.path.getsize(out_path)} bytes, {len(entries)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
