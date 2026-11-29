#!/usr/bin/env python3
"""Copy web/ into the firmware build, gzipping text files so they load faster over the hotspot.

usage: pack_web.py <web_dir> <out_dir> <stamp_file>

Compressible files are stored only as <name>.gz; the board's web server sends them with
Content-Encoding: gzip. Everything else (images, game ROMs) is copied as-is.
"""
import gzip
import shutil
import sys
from pathlib import Path

GZIP_EXTS = {".html", ".js", ".css", ".json", ".svg", ".txt", ".webmanifest", ".wasm"}
MAX_NAME = 60  # LittleFS name limit is 64 bytes; leave room for ".gz"


def main() -> None:
    src, out, stamp = (Path(a) for a in sys.argv[1:4])
    if out.exists():
        shutil.rmtree(out)
    total_in = total_out = 0
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if f.is_dir() or any(p.startswith(".") for p in rel.parts):
            continue
        if len(f.name) > MAX_NAME:
            sys.exit(f"pack_web: file name too long for LittleFS: {rel}")
        data = f.read_bytes()
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if f.suffix.lower() in GZIP_EXTS:
            data = gzip.compress(data, compresslevel=9, mtime=0)
            dest = dest.with_name(dest.name + ".gz")
        dest.write_bytes(data)
        total_in += f.stat().st_size
        total_out += len(data)
    out.mkdir(parents=True, exist_ok=True)
    stamp.write_text(f"{total_out}\n")
    print(f"pack_web: {total_in // 1024} KB of web files -> {total_out // 1024} KB on flash")


if __name__ == "__main__":
    main()
