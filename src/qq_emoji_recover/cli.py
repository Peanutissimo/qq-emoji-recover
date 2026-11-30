from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Sequence

from .organizer import recover_emoji
from .discovery import documents_dir, find_caches


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qq-emoji-recover",
        description="Collect QQ emoji cache files, restore extensions from real file signatures, and deduplicate by SHA-256.",
    )
    parser.add_argument(
        "sources",
        nargs="*",
        type=Path,
        help="源文件或目录。省略时进入交互选择。",
    )
    parser.add_argument("--qq-root", type=Path, help="在指定的 Tencent Files 目录下查找账号。")
    parser.add_argument("--list-paths", action="store_true", help="列出可用缓存路径后退出。")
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


def _choose(labels: Sequence[str], prompt: str) -> int:
    for number, label in enumerate(labels, 1):
        print(f"  {number}. {label}")
    while True:
        value = input(prompt + "（输入序号，q 退出）：").strip()
        if value.lower() == "q":
            raise EOFError
        if value in {str(i) for i in range(1, len(labels) + 1)}:
            return int(value) - 1
        print("请输入列表中的序号。")


def _select_source(caches: Sequence[Path]) -> Path:
    index = _choose([str(p) for p in caches] + ["手动输入表情目录"], "选择缓存目录")
    if index == len(caches):
        while True:
            value = input("表情目录路径（q 退出）：").strip().strip('"')
            if value.lower() == "q":
                raise EOFError
            if value and Path(value).expanduser().is_dir():
                source = Path(value).expanduser()
                break
            print("找不到该目录，请检查路径。")
    else:
        source = caches[index]
    scopes = [("整个目录", source)]
    if source.name.lower() == "emoji":
        for label, relative in (("收藏原图", "personal_emoji/Ori"), ("收到的表情", "emoji-recv"), ("商城表情", "marketface")):
            path = source / relative
            if path.is_dir():
                scopes.append((label, path))
    if len(scopes) > 1:
        return scopes[_choose([label for label, _ in scopes], "选择扫描范围")][1]
    return source


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.sources and (args.list_paths or args.qq_root):
        parser.error("显式源路径不能与 --qq-root 或 --list-paths 一起使用。")
    if not args.sources:
        root = args.qq_root or documents_dir() / "Tencent Files"
        try:
            caches = find_caches(root)
        except OSError as exc:
            print(f"无法读取 {root}：{exc}", file=sys.stderr)
            caches = []
        if not caches:
            print(f"在 {root} 下未发现 QQ 缓存。可用 --qq-root 指定 Tencent Files 目录。", file=sys.stderr)
        if args.list_paths:
            for path in caches:
                print(path)
            return 0 if caches else 1
        try:
            source = _select_source(caches)
            mode = "试扫描（写入 CSV）" if args.dry_run else {"copy": "复制", "move": "移动源文件", "hardlink": "创建硬链接"}[args.action]
            print(f"来源：{source.resolve()}\n输出：{args.output.resolve()}\n操作：{mode}")
            if input("开始？[y/N] ").strip().lower() != "y":
                return 0
            args.sources = [source]
        except (EOFError, KeyboardInterrupt):
            print("\n已取消。")
            return 0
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
