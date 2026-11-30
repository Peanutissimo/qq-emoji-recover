from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .organizer import recover_emoji


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qq-emoji-recover",
        description="Collect QQ emoji cache files, restore extensions from real file signatures, and deduplicate by SHA-256.",
    )
    parser.add_argument(
        "sources",
        nargs="+",
        type=Path,
        help="Source file or directory. Directories are scanned recursively.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("RecoveredEmoji"),
        help="Output directory for recovered unique files. Default: RecoveredEmoji",
    )
    parser.add_argument(
        "--action",
        choices=["copy", "move", "hardlink"],
        default="copy",
        help="How to place unique files in the output directory. Default: copy",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Write reports only; do not copy, move, or link recovered files.",
    )
    parser.add_argument(
        "--include-unknown",
        action="store_true",
        help="Also collect files whose format cannot be identified, using .bin.",
    )
    parser.add_argument(
        "--include-metadata",
        action="store_true",
        help="Also collect detected metadata files such as JSON.",
    )
    parser.add_argument(
        "--group-by-format",
        action="store_true",
        help="Create format subfolders such as gif, png, jpeg, webp.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="CSV manifest path. Default: <output>/manifest.csv",
    )
    parser.add_argument(
        "--duplicates",
        type=Path,
        help="CSV duplicate report path. Default: <output>/duplicates.csv",
    )
    parser.add_argument(
        "--hash-prefix-length",
        type=int,
        default=16,
        help="Characters of SHA-256 prefix used in output filenames. Default: 16",
    )
    parser.add_argument(
        "--progress-every",
        type=int,
        default=500,
        help="Print one progress line every N scanned files. Use 0 to disable. Default: 500",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    stats = recover_emoji(
        args.sources,
        args.output,
        action=args.action,
        dry_run=args.dry_run,
        include_unknown=args.include_unknown,
        include_metadata=args.include_metadata,
        group_by_format=args.group_by_format,
        manifest_path=args.manifest,
        duplicates_path=args.duplicates,
        hash_prefix_length=args.hash_prefix_length,
        progress_every=args.progress_every,
    )
    print(
        "done: "
        f"scanned={stats.scanned}, recovered={stats.recovered}, "
        f"duplicates={stats.duplicates}, skipped_unknown={stats.skipped_unknown}, "
        f"skipped_metadata={stats.skipped_metadata}, skipped_empty={stats.skipped_empty}, "
        f"errors={stats.errors}"
    )
    return 1 if stats.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
