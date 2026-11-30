from __future__ import annotations

from dataclasses import dataclass
import csv
import hashlib
import os
from pathlib import Path
import re
import shutil
from typing import Iterator, Optional, Sequence

from .detector import DetectedFormat, UNKNOWN_FORMAT, detect_format


HEADER_BYTES = 1024 * 1024
CHUNK_BYTES = 1024 * 1024

MANIFEST_FIELDS = [
    "status",
    "source_path",
    "output_path",
    "duplicate_of",
    "sha256",
    "size",
    "detected_format",
    "mime",
    "original_extension",
    "restored_extension",
]

DUPLICATE_FIELDS = [
    "duplicate_source",
    "kept_source",
    "kept_output",
    "sha256",
    "size",
]


@dataclass
class RecoverStats:
    scanned: int = 0
    recovered: int = 0
    duplicates: int = 0
    skipped_unknown: int = 0
    skipped_metadata: int = 0
    skipped_empty: int = 0
    errors: int = 0
    bytes_scanned: int = 0
    bytes_recovered: int = 0


@dataclass(frozen=True)
class HashResult:
    sha256: str
    header: bytes
    size: int


def recover_emoji(
    sources: Sequence[Path],
    output_dir: Path,
    *,
    action: str = "copy",
    dry_run: bool = False,
    include_unknown: bool = False,
    include_metadata: bool = False,
    group_by_format: bool = False,
    manifest_path: Optional[Path] = None,
    duplicates_path: Optional[Path] = None,
    hash_prefix_length: int = 16,
    progress_every: int = 500,
) -> RecoverStats:
    if action not in {"copy", "move", "hardlink"}:
        raise ValueError(f"Unsupported action: {action}")
    if hash_prefix_length < 8 or hash_prefix_length > 64:
        raise ValueError("hash_prefix_length must be between 8 and 64")

    output_dir = output_dir.resolve()
    manifest_path = (manifest_path or output_dir / "manifest.csv").resolve()
    duplicates_path = (duplicates_path or output_dir / "duplicates.csv").resolve()
    if manifest_path == duplicates_path:
        raise ValueError("Use separate paths for the two CSV reports")
    for source in sources:
        root = source.resolve(strict=True)
        if _is_under(root, output_dir):
            raise ValueError("The output directory cannot contain a source")
        for report in (manifest_path, duplicates_path):
            if _is_under(report, root) and not _is_under(report, output_dir):
                raise ValueError("Place reports outside the source or in the output directory")

    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        duplicates_path.parent.mkdir(parents=True, exist_ok=True)

    stats = RecoverStats()
    seen: dict[str, dict[str, str]] = {}

    manifest_file = _open_csv_for_write(manifest_path, dry_run)
    duplicates_file = _open_csv_for_write(duplicates_path, dry_run)
    try:
        manifest_writer = csv.DictWriter(manifest_file, fieldnames=MANIFEST_FIELDS)
        duplicates_writer = csv.DictWriter(duplicates_file, fieldnames=DUPLICATE_FIELDS)
        manifest_writer.writeheader()
        duplicates_writer.writeheader()

        for source in _iter_files(sources, output_dir):
            stats.scanned += 1
            try:
                hash_result = _hash_file(source)
                stats.bytes_scanned += hash_result.size
                if hash_result.size == 0:
                    stats.skipped_empty += 1
                    _write_manifest(manifest_writer, "skipped_empty", source, "", "", "", 0)
                    continue

                detected = detect_format(hash_result.header)
                if detected == UNKNOWN_FORMAT and not include_unknown:
                    stats.skipped_unknown += 1
                    _write_manifest(
                        manifest_writer,
                        "skipped_unknown",
                        source,
                        "",
                        "",
                        hash_result.sha256,
                        hash_result.size,
                        detected,
                    )
                    continue
                if detected.media_type == "metadata" and not include_metadata:
                    stats.skipped_metadata += 1
                    _write_manifest(
                        manifest_writer,
                        "skipped_metadata",
                        source,
                        "",
                        "",
                        hash_result.sha256,
                        hash_result.size,
                        detected,
                    )
                    continue

                if hash_result.sha256 in seen:
                    stats.duplicates += 1
                    kept = seen[hash_result.sha256]
                    manifest_writer.writerow(
                        _manifest_row(
                            "duplicate",
                            source,
                            "",
                            kept["output_path"],
                            hash_result.sha256,
                            hash_result.size,
                            detected,
                        )
                    )
                    duplicates_writer.writerow(
                        {
                            "duplicate_source": str(source),
                            "kept_source": kept["source_path"],
                            "kept_output": kept["output_path"],
                            "sha256": hash_result.sha256,
                            "size": hash_result.size,
                        }
                    )
                    continue

                target = _target_path(
                    source,
                    output_dir,
                    detected,
                    hash_result.sha256,
                    hash_prefix_length,
                    group_by_format,
                )
                target = _resolve_target_conflict(target, hash_result.sha256)
                if not dry_run:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    _place_file(source, target, action)

                seen[hash_result.sha256] = {
                    "source_path": str(source),
                    "output_path": str(target),
                }
                stats.recovered += 1
                stats.bytes_recovered += hash_result.size
                manifest_writer.writerow(
                    _manifest_row(
                        "recovered" if not dry_run else "would_recover",
                        source,
                        target,
                        "",
                        hash_result.sha256,
                        hash_result.size,
                        detected,
                    )
                )

                if progress_every and stats.scanned % progress_every == 0:
                    print(
                        f"scanned={stats.scanned} recovered={stats.recovered} "
                        f"duplicates={stats.duplicates} unknown={stats.skipped_unknown} "
                        f"metadata={stats.skipped_metadata}"
                    )
            except OSError as exc:
                stats.errors += 1
                manifest_writer.writerow(
                    {
                        **_manifest_row("error", source, "", "", "", 0),
                        "detected_format": type(exc).__name__,
                        "mime": str(exc),
                    }
                )
    finally:
        manifest_file.close()
        duplicates_file.close()

    return stats


def _iter_files(sources: Sequence[Path], output_dir: Path) -> Iterator[Path]:
    for source in sources:
        resolved = source.resolve()
        if not resolved.exists():
            raise FileNotFoundError(resolved)
        if resolved.is_file():
            if not _is_under(resolved, output_dir):
                yield resolved
            continue
        for directory, dirs, files in os.walk(resolved):
            parent = Path(directory)
            dirs[:] = sorted(name for name in dirs if (parent / name).resolve() != output_dir)
            for name in sorted(files):
                path = parent / name
                if path.is_file() and not path.is_symlink():
                    yield path


def _hash_file(path: Path) -> HashResult:
    digest = hashlib.sha256()
    header = bytearray()
    size = 0
    with path.open("rb") as file:
        while True:
            chunk = file.read(CHUNK_BYTES)
            if not chunk:
                break
            if len(header) < HEADER_BYTES:
                remaining = HEADER_BYTES - len(header)
                header.extend(chunk[:remaining])
            digest.update(chunk)
            size += len(chunk)
    return HashResult(digest.hexdigest(), bytes(header), size)


def _target_path(
    source: Path,
    output_dir: Path,
    detected: DetectedFormat,
    sha256: str,
    hash_prefix_length: int,
    group_by_format: bool,
) -> Path:
    stem = _safe_stem(source.stem) or "emoji"
    extension = detected.extension
    filename = f"{sha256[:hash_prefix_length]}_{stem}{extension}"
    if group_by_format:
        return output_dir / detected.name / filename
    return output_dir / filename


def _place_file(source: Path, target: Path, action: str) -> None:
    if target.exists():
        return
    if action == "copy":
        shutil.copy2(source, target)
    elif action == "move":
        shutil.move(str(source), str(target))
    elif action == "hardlink":
        os.link(source, target)
    else:
        raise ValueError(f"Unsupported action: {action}")


def _resolve_target_conflict(target: Path, sha256: str) -> Path:
    if not target.exists():
        return target
    if _sha256_file(target) == sha256:
        return target

    stem = target.stem
    suffix = target.suffix
    for counter in range(2, 10000):
        candidate = target.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        if _sha256_file(candidate) == sha256:
            return candidate
    raise FileExistsError(f"Could not find an available target name for {target}")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while True:
            chunk = file.read(CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _open_csv_for_write(path: Path, dry_run: bool):
    if dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path.open("w", newline="", encoding="utf-8-sig")


def _write_manifest(
    writer: csv.DictWriter,
    status: str,
    source: Path,
    output_path: object,
    duplicate_of: object,
    sha256: str,
    size: int,
    detected: DetectedFormat = UNKNOWN_FORMAT,
) -> None:
    writer.writerow(_manifest_row(status, source, output_path, duplicate_of, sha256, size, detected))


def _manifest_row(
    status: str,
    source: Path,
    output_path: object,
    duplicate_of: object,
    sha256: str,
    size: int,
    detected: DetectedFormat = UNKNOWN_FORMAT,
) -> dict[str, object]:
    return {
        "status": status,
        "source_path": str(source),
        "output_path": str(output_path),
        "duplicate_of": str(duplicate_of),
        "sha256": sha256,
        "size": size,
        "detected_format": detected.name,
        "mime": detected.mime,
        "original_extension": source.suffix.lower(),
        "restored_extension": detected.extension,
    }


def _safe_stem(stem: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", stem).strip(" ._")
    return cleaned[:80]


def _is_under(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False
