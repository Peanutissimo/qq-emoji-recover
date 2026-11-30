"""Discover QQ caches without walking the contents of account directories."""

import os
from pathlib import Path
import sys


def documents_dir() -> Path:
    if sys.platform == "win32":
        import winreg

        key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as folders:
                value, _ = winreg.QueryValueEx(folders, "Personal")
            return Path(os.path.expandvars(value))
        except OSError:
            pass
    return Path.home() / "Documents"


def find_caches(root: Path) -> list[Path]:
    """Inspect only known cache locations directly below numeric QQ accounts."""
    if not root.exists():
        return []
    caches = []
    for account in sorted(root.iterdir()):
        if account.name.isascii() and account.name.isdigit() and account.is_dir():
            for relative in ("nt_qq/nt_data/Emoji", "Image"):
                candidate = account / relative
                if candidate.is_dir():
                    caches.append(candidate)
    return caches
