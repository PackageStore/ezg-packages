#!/usr/bin/env python3
"""Prune unreferenced images and embedded version snapshots from a .figcraft archive.

Auto-removes dead/replaced images and embedded version history (git tracks history)
and enforces a hard size ceiling (default: 100 MB).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

MAX_BYTES_DEFAULT = 100 * 1024 * 1024


def collect_referenced_hashes(doc: dict) -> set[str]:
    used: set[str] = set()

    def walk(obj: object) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k == "imageIndex":
                    continue
                if isinstance(v, str) and len(v) == 64:
                    if all(c in "0123456789abcdef" for c in v):
                        used.add(v)
                else:
                    walk(v)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    for key, val in doc.items():
        if key == "imageIndex":
            continue
        walk(val)
    return used


def verify_with_cli(path: Path) -> None:
    cli = shutil.which("figcraft-cli") or str(Path.home() / ".local/bin/figcraft-cli")
    if not os.path.exists(cli):
        return
    proc = subprocess.run(
        [cli, "info", str(path)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"figcraft-cli verification failed: {proc.stderr or proc.stdout}")


def prune_figcraft(
    path: Path,
    *,
    keep_versions: bool = False,
    max_bytes: int = MAX_BYTES_DEFAULT,
    verify: bool = True,
) -> dict:
    before_size = path.stat().st_size
    with zipfile.ZipFile(path, "r") as zin:
        doc = json.loads(zin.read("document.json"))
        used = collect_referenced_hashes(doc)

        kept_index = []
        orig_index = doc.get("imageIndex", [])
        for entry in orig_index:
            h = entry if isinstance(entry, str) else entry.get("hash", "")
            if h in used:
                kept_index.append(entry)
        doc["imageIndex"] = kept_index
        new_doc_bytes = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

        removed_images = 0
        removed_versions = 0
        kept_images = 0

        fd, tmp_name = tempfile.mkstemp(prefix=".figcraft-prune-", suffix=".figcraft", dir=path.parent)
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with zipfile.ZipFile(tmp_path, "w") as zout:
                for info in zin.infolist():
                    name = info.filename
                    if name == "document.json":
                        zi = zipfile.ZipInfo("document.json", date_time=info.date_time)
                        zi.compress_type = zipfile.ZIP_DEFLATED
                        zout.writestr(zi, new_doc_bytes)
                        continue
                    if name.startswith("versions/"):
                        if not keep_versions:
                            removed_versions += 1
                            continue
                    if name.startswith("images/"):
                        h = name.split("/", 1)[1]
                        if h not in used:
                            removed_images += 1
                            continue
                        kept_images += 1
                    data = zin.read(name)
                    zi = zipfile.ZipInfo(name, date_time=info.date_time)
                    zi.compress_type = info.compress_type
                    zout.writestr(zi, data)

            if verify:
                verify_with_cli(tmp_path)

            after_size = tmp_path.stat().st_size
            if after_size >= max_bytes:
                raise RuntimeError(
                    f"Pruned {path} is still {after_size / 1e6:.2f} MB (>= {max_bytes / 1e6:.0f} MB limit)"
                )
            zin.close()  # Windows cannot replace a file that is still open
            os.replace(tmp_path, path)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink()
            raise

    return {
        "path": str(path),
        "before_mb": round(before_size / 1e6, 2),
        "after_mb": round(after_size / 1e6, 2),
        "saved_mb": round((before_size - after_size) / 1e6, 2),
        "kept_images": kept_images,
        "removed_images": removed_images,
        "removed_versions": removed_versions,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Prune unused images and version history from a .figcraft file")
    ap.add_argument("file", type=Path, help="Path to .figcraft file")
    ap.add_argument("--keep-versions", action="store_true", help="Keep embedded versions/ snapshots")
    ap.add_argument("--max-mb", type=float, default=100.0, help="Hard size ceiling in MB (default: 100)")
    ap.add_argument("--no-verify", action="store_true", help="Skip figcraft-cli open check")
    args = ap.parse_args()

    res = prune_figcraft(
        args.file,
        keep_versions=args.keep_versions,
        max_bytes=int(args.max_mb * 1024 * 1024),
        verify=not args.no_verify,
    )
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
