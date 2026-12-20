#!/usr/bin/env python3
"""Fast size audit and upload guard for the Sonic.EXE HTML5 bundle."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

MIB = 1024 * 1024


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Compiled HTML5 output directory")
    parser.add_argument("--limit-mb", type=int, default=900, help="Maximum allowed size in MiB")
    args = parser.parse_args()

    root = args.root
    if not root.is_dir():
        raise SystemExit(f"HTML5 output directory does not exist: {root}")

    files = [path for path in root.rglob("*") if path.is_file()]
    directory_sizes: dict[str, int] = defaultdict(int)
    extension_sizes: dict[str, int] = defaultdict(int)
    total = 0
    file_sizes = []
    for path in files:
        size = path.stat().st_size
        total += size
        relative = path.relative_to(root)
        bucket = "/".join(relative.parts[:2]) if len(relative.parts) > 1 else "(root files)"
        directory_sizes[bucket] += size
        extension_sizes[path.suffix.lower() or "(no extension)"] += size
        file_sizes.append((size, path))

    print(f"HTML5 PAYLOAD: {total / MIB:.1f} MiB across {len(files)} files")
    print("\nLargest output directories (top two path levels):")
    for name, size in sorted(directory_sizes.items(), key=lambda item: item[1], reverse=True)[:30]:
        print(f"  {size / MIB:9.1f} MiB  {name}")

    print("\nLargest file types:")
    for extension, size in sorted(extension_sizes.items(), key=lambda item: item[1], reverse=True)[:20]:
        print(f"  {size / MIB:9.1f} MiB  {extension}")

    print("\nLargest individual files:")
    for size, path in sorted(file_sizes, reverse=True, key=lambda item: item[0])[:40]:
        print(f"  {size / MIB:9.1f} MiB  {path.relative_to(root)}")

    limit = args.limit_mb * MIB
    if total > limit:
        raise SystemExit(
            f"Refusing to upload {total / MIB:.1f} MiB: the configured safety limit is "
            f"{args.limit_mb} MiB. Use this report to identify safe size reductions."
        )
    print(f"Payload is within the {args.limit_mb} MiB safety limit.")


if __name__ == "__main__":
    main()
