from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Optional


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class DetectedFormat:
    name: str
    extension: str
    mime: str
    media_type: str = "media"


UNKNOWN_FORMAT = DetectedFormat("unknown", ".bin", "application/octet-stream", "unknown")


def detect_format(header: bytes) -> DetectedFormat:
    """Detect a file format from leading bytes, ignoring the filename."""
    if header.startswith(b"\xff\xd8\xff"):
        return DetectedFormat("jpeg", ".jpg", "image/jpeg", "image")
    if header.startswith(PNG_SIGNATURE):
        name = "apng" if _looks_like_apng(header) else "png"
        return DetectedFormat(name, ".png", "image/png", "image")
    if header.startswith((b"GIF87a", b"GIF89a")):
        return DetectedFormat("gif", ".gif", "image/gif", "image")
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return DetectedFormat("webp", ".webp", "image/webp", "image")
    if header.startswith(b"BM"):
        return DetectedFormat("bmp", ".bmp", "image/bmp", "image")
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return DetectedFormat("tiff", ".tiff", "image/tiff", "image")
    if header.startswith(b"\x00\x00\x01\x00"):
        return DetectedFormat("ico", ".ico", "image/vnd.microsoft.icon", "image")
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return DetectedFormat("mp4", ".mp4", "video/mp4", "video")
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return DetectedFormat("webm", ".webm", "video/webm", "video")
    if header.startswith(b"PK\x03\x04"):
        return DetectedFormat("zip", ".zip", "application/zip", "archive")

    json_format = _detect_json(header)
    if json_format:
        return json_format

    return UNKNOWN_FORMAT


def _looks_like_apng(header: bytes) -> bool:
    offset = len(PNG_SIGNATURE)
    while offset + 12 <= len(header):
        chunk_length = int.from_bytes(header[offset : offset + 4], "big")
        chunk_type = header[offset + 4 : offset + 8]
        if chunk_type == b"acTL":
            return True
        if chunk_type in {b"IDAT", b"IEND"}:
            return False
        next_offset = offset + 12 + chunk_length
        if next_offset <= offset:
            return False
        offset = next_offset
    return False


def _detect_json(header: bytes) -> Optional[DetectedFormat]:
    stripped = header.lstrip()
    if not stripped.startswith((b"{", b"[")):
        return None
    try:
        json.loads(stripped.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return DetectedFormat("json", ".json", "application/json", "metadata")

