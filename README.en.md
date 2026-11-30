# QQ 表情吸尘器 (QQ Emoji Vacuum)

[简体中文](README.md)

Collect stickers from the QQ cache, restore their correct extensions, and export one copy of each file. The default mode keeps your originals.

QQ may save GIF, PNG, APNG, WEBP, JPEG, and other media files with misleading names such as `.jpg`, `.tmp`, `.jtmp`, or no extension. This tool ignores the filename, detects the real format from file signatures, renames the output extension, and deduplicates by SHA-256 content hash.

## Features

- Recursively scan one or more QQ emoji folders.
- Restore output extensions from magic bytes instead of trusting `.jpg`.
- Deduplicate exact same files by SHA-256.
- Default mode copies files and never deletes originals.
- Optional `copy`, `move`, or `hardlink` placement.
- Write `manifest.csv` and `duplicates.csv` for auditing.
- No third-party Python dependencies.

Detected formats include JPEG, PNG/APNG, GIF, WEBP, BMP, TIFF, ICO, MP4, WEBM, ZIP, and JSON metadata. JSON metadata is skipped by default unless `--include-metadata` is used. Unknown files are skipped unless `--include-unknown` is used.

## Install

```bash
python -m pip install .
```

To run from a source checkout with Python 3.9 or later:

```powershell
$env:PYTHONPATH = "src"
python -m qq_emoji_recover --help
```

## Locate the QQ cache on Windows

Run `qq-emoji-recover` to select an account cache and sticker category in the Chinese-language CLI. Review the paths and action, then enter `y` to start. Use `--list-paths` for discovery only, or `--qq-root "D:\QQ data\Tencent Files"` for a custom account root. You can also enter a cache directory manually. Explicit source paths continue to work in scripts.

Press `Win + R` and enter `shell:Personal` to open your Documents folder. A common NTQQ cache path relative to Documents is `Tencent Files\<QQ number>\nt_qq\nt_data\Emoji`. Use the whole `Emoji` folder to scan all cached stickers, or choose `personal_emoji\Ori` for original favorites, `emoji-recv` for received stickers, or `marketface` for store packs. Some store files use an unsupported format.

For a custom storage location, check the data directory in QQ settings. For older QQ versions, look under the account's `Image` folder and select the subfolder containing the images.

## Usage

From the directory that contains `Emoji`:

```powershell
qq-emoji-recover .\Emoji -o .\RecoveredEmoji
```

Dry run first if you want reports without writing recovered files:

```powershell
qq-emoji-recover .\Emoji -o .\RecoveredEmoji --dry-run
```

Group files by detected format:

```powershell
qq-emoji-recover .\Emoji -o .\RecoveredEmoji --group-by-format
```

Use hard links to save disk space on the same drive:

```powershell
qq-emoji-recover .\Emoji -o .\RecoveredEmoji --action hardlink
```

Move only unique files into the output folder:

```powershell
qq-emoji-recover .\Emoji -o .\RecoveredEmoji --action move
```

`move` affects only the first unique copy of each file. Duplicate source files are left in place and recorded in `duplicates.csv`.

## Output

Recovered filenames are deterministic:

```text
<sha256-prefix>_<original-stem>.<restored-extension>
```

Example:

```text
9f86d081884c7d65_funny.gif
```

Reports:

- `manifest.csv`: every scanned file and its status.
- `duplicates.csv`: duplicate source paths and the unique file they map to.

Statuses in `manifest.csv`:

- `recovered`: unique media copied, moved, or linked.
- `duplicate`: exact duplicate skipped.
- `skipped_metadata`: metadata such as JSON skipped.
- `skipped_unknown`: file signature was not recognized.
- `skipped_empty`: zero-byte file skipped.
- `error`: file could not be read or placed.

## Recommended Workflow

```powershell
$env:PYTHONPATH = "src"
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji --dry-run
python -m qq_emoji_recover ..\Emoji -o ..\RecoveredEmoji
```

Run these commands from the repository directory, with the cache in a sibling folder named `Emoji`. Keep the CSV reports private because they include absolute file paths. Hard links share file contents with the original cache. Editing a linked export also edits the original.

## Notes

- This tool does not transcode files. It restores names and extensions based on the bytes already stored by QQ.
- APNG is a PNG-compatible format, so APNG files are written with `.png`.
- Deduplication is exact-byte deduplication. Visually identical images with different compression are not considered duplicates.
- If the output directory is inside a scanned source directory, it is skipped during scanning.
